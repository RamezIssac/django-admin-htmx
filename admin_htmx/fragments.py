"""Turn a stock admin response into the answer an htmx request asked for."""

from urllib.parse import urlsplit

from django.contrib.admin.options import IS_POPUP_VAR
from django.contrib.messages import get_messages
from django.core.exceptions import NON_FIELD_ERRORS
from django.http import HttpResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.utils.cache import patch_vary_headers
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from django.utils.translation import ngettext
from django_htmx.http import HttpResponseClientRedirect, push_url, reselect, reswap, retarget, trigger_client_event
from render_block import BlockNotFound, render_block_to_string

ANSWER_HEADER = "X-Admin-Htmx"
CONTENT_TARGET = "content-main"
MESSAGES_SLOT = "admin-htmx-messages"
DIALOG_BODY = "admin-htmx-dialog-body"
DIALOG_CONTENT = "admin-htmx-dialog-content"
ERRORS_EVENT = "admin-htmx:errors"
ERRORS_NOTE = "__note__"
VALIDATE = "_validate"
PRELOAD_HEADER = "HX-Preloaded"


def wants_fragment(request):
    """An htmx request for part of a page: not boosted, not a history restore, not a popup window."""
    htmx = getattr(request, "htmx", None)
    popup = IS_POPUP_VAR in request.GET or IS_POPUP_VAR in request.POST
    return bool(htmx) and not htmx.boosted and not htmx.history_restore_request and not popup


def context(response):
    """The response's template context; empty for a response without one."""
    return getattr(response, "context_data", None) or {}


def render_block(response, request, name):
    """Block ``name`` of the response's own template, rendered with the response's own context."""
    context = response.resolve_context(response.context_data)
    return mark_safe(render_block_to_string(response.template_name, name, context, request))


def optional_block(response, request, name):
    """Block ``name`` as ``render_block`` gives it; empty when the template lacks it."""
    try:
        return render_block(response, request, name)
    except BlockNotFound:
        return ""


def messages_slot(response, request):
    """The ``messages`` block as an out-of-band swap into the messages slot; empty when the template lacks it."""
    messages = optional_block(response, request, "messages")
    return format_html('<div id="{}" hx-swap-oob="innerHTML">{}</div>', MESSAGES_SLOT, messages)


def title_tag(response, request):
    """The ``title`` block as a ``<title>``, which htmx moves into the page head; empty when the template lacks it."""
    title = optional_block(response, request, "title").strip()
    return format_html("<title>{}</title>", mark_safe(title)) if title else ""


def content(response, request):
    """Content answer: the page title, the messages slot, then the ``content`` block. Raises BlockNotFound without one."""
    html = render_block(response, request, "content")
    response.content = title_tag(response, request) + messages_slot(response, request) + html
    response[ANSWER_HEADER] = "content"


def dialog(response, request):
    """Dialog answer: the messages slot, then the ``content`` block wrapped and retargeted into the dialog."""
    html = render_block(response, request, "content")
    title = response.context_data.get("title", "")
    wrapped = format_html('<div id="{}" data-title="{}">{}</div>', DIALOG_CONTENT, title, html)
    response.content = messages_slot(response, request) + wrapped
    response[ANSWER_HEADER] = "dialog"
    retarget(response, f"#{DIALOG_BODY}")
    reselect(response, f"#{DIALOG_CONTENT}")
    reswap(response, "innerHTML")
    push_url(response, False)


def anchor(field):
    """The id of the element a field's errors belong next to: its input, the first one of a field with several."""
    names = getattr(field.field.widget, "widgets_names", None)
    return f"{field.auto_id}{names[0]}" if names else field.id_for_label


def form_errors(context):
    """``(slot, anchor, ErrorList)`` for every error of a change form: the main form, then each inline formset.

    A field's slot is its HTML name, non-field errors use ``__all__`` with the form's prefix. The anchor is the id of
    the element the error belongs next to: the field, a row's first visible field, the inline group, or none.
    """
    forms = [context["adminform"].form]
    for inline in context["inline_admin_formsets"]:
        formset = inline.formset
        if errors := formset.non_form_errors():
            yield formset.add_prefix(NON_FIELD_ERRORS), f"{formset.prefix}-group", errors
        forms.extend(formset.forms)
    for form in forms:
        first = next(iter(form.visible_fields()), None)
        for name, errors in form.errors.items():
            field = form[name] if name != NON_FIELD_ERRORS else first if form.prefix else None
            yield form.add_prefix(name), anchor(field) if field else "", errors


def error_slots(response, slots):
    """Make ``response`` an errors answer: one out-of-band element per ``(slot, anchor, html)`` and no other swap."""
    html = '<div id="errors-{}" data-anchor="{}" hx-swap-oob="innerHTML">{}</div>'
    response.content = format_html_join("", html, slots)
    response[ANSWER_HEADER] = "errors"
    reswap(response, "none")
    push_url(response, False)


def errors(response, request):
    """Errors answer: the error note, then one out-of-band element per error; the form on the page stays as typed."""
    count = len(response.context_data["errors"])
    text = ngettext("Please correct the error below.", "Please correct the errors below.", count)
    note = (ERRORS_NOTE, "", format_html('<p class="errornote">{}</p>', text))
    error_slots(response, [note, *form_errors(response.context_data)])
    trigger_client_event(response, ERRORS_EVENT)


def password_errors(response, request):
    """Errors answer of the user password page, whose context has ``adminForm`` and ``form`` and no inlines."""
    context = response.context_data
    context.update(adminform=context["adminForm"], inline_admin_formsets=[], errors=context["form"].errors)
    errors(response, request)  # pragma: no mutate (errors reads no request)


def field_errors(result, names):
    """``(slot, anchor, ErrorList)`` of each field in a dry run's forms that owns an input named in ``names``.

    A field with several inputs (a split date and time) answers to each input's name. A valid field has an empty list.
    """
    forms = [result.form, *(form for formset in result.formsets for form in formset.forms)]
    for form in forms:
        for field in form:
            suffixes = ["", *getattr(field.field.widget, "widgets_names", [])]
            if names.intersection(field.html_name + suffix for suffix in suffixes):
                yield field.html_name, anchor(field), field.errors


def validation(result, names):
    """Errors answer of a live validation: one element per named field, empty for a valid one, without the note."""
    response = HttpResponse()
    error_slots(response, field_errors(result, set(names)))
    return response


def preloaded(request, response):
    """The response for a preload (``HX-Preloaded``): a 204 in place of one that would show or store a message."""
    messages = get_messages(request)
    if PRELOAD_HEADER not in request.headers or not messages:
        return response
    # a message the view added is not stored: the click asks again
    messages.added_new = False  # pragma: no mutate
    return HttpResponse(status=204)


def respond(request, response, answer=None, *, follow_same_page=False):
    """The htmx answer for a stock admin response: ``answer`` renders it, and a redirect becomes ``HX-Redirect``.

    A content answer goes only to a request for ``#content-main``, and a redirect to the requested path is left to
    the XHR when ``follow_same_page``. A preload that would show or store a message gets a 204 (``preloaded``).
    """
    response = preloaded(request, response)
    if wants_fragment(request):
        # a request for the page region keeps the stock page: the script places it
        if answer is content and request.htmx.target != CONTENT_TARGET:
            answer = None  # pragma: no mutate
        if isinstance(response, HttpResponseRedirect):
            if not (follow_same_page and urlsplit(response.url).path in ("", request.path)):
                response = HttpResponseClientRedirect(response.url)
        elif answer and isinstance(response, TemplateResponse) and not response.is_rendered:
            try:
                answer(response, request)
            except BlockNotFound:
                pass  # a template without the block keeps the stock page
    patch_vary_headers(response, ("HX-Request", "HX-Target", PRELOAD_HEADER))
    return response
