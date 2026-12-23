from django import forms
from django.contrib.admin.utils import unquote
from django.core.exceptions import PermissionDenied
from django.forms.widgets import Script
from django.http import Http404, HttpResponseBadRequest
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect

from . import checks, conf, fragments


class HtmxAdminMixin:
    """Answers htmx requests to the stock admin views with fragments of their own templates."""

    htmx_enabled = True
    htmx_native_actions = ()
    htmx_page_moves = True
    htmx_live_validation = False
    htmx_preload = "press"

    def htmx_respond(self, request, response, answer=None, *, follow_same_page=False):
        """The htmx answer for one of this admin's responses; the stock response when htmx is disabled."""
        if not self.htmx_enabled:
            return response
        return fragments.respond(request, response, answer, follow_same_page=follow_same_page)

    def changelist_view(self, request, extra_context=None):
        """The changelist; an action's own page (no ``cl`` in its context) opens in the dialog."""
        response = super().changelist_view(request, extra_context)
        listed = "cl" in fragments.context(response)
        answer = fragments.content if listed else fragments.dialog
        return self.htmx_respond(request, response, answer, follow_same_page=True)

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        """The add and change form: an invalid POST answers with its errors only, a saved one with ``HX-Redirect``.

        ``_saveasnew`` keeps the stock page: an invalid save-as-new turns the page into an add form. A POST that
        carries ``_validate`` is a live validation and never reaches the stock view.
        """
        if fragments.VALIDATE in request.POST:
            return self.htmx_validate(request, object_id)
        response = super().changeform_view(request, object_id, form_url, extra_context)
        if request.method != "POST":
            answer = fragments.content
        elif fragments.context(response).get("errors") and "_saveasnew" not in request.POST:
            answer = fragments.errors
        else:
            answer = None
        return self.htmx_respond(request, response, answer)

    @method_decorator(csrf_protect)
    def htmx_validate(self, request, object_id):
        """Live validation: the errors of the fields named in ``_validate``, from a dry run that saves nothing.

        The permission is the save's: add, or change on the object. Switched off, the answer is 400.
        """
        if not (self.htmx_enabled and self.htmx_live_validation):
            return HttpResponseBadRequest("Live validation is switched off for this admin.")
        from admin_api_mcp.writes import dry_run_changeform  # the optional extra (check E003)

        add = object_id is None
        obj = None if add else self.get_object(request, unquote(object_id))
        if not (self.has_add_permission(request) if add else self.has_change_permission(request, obj)):
            raise PermissionDenied
        if not add and obj is None:
            raise Http404
        request.is_dry_run = True  # for the admin's own validation code, as django-admin-api-mcp sets it
        try:
            result = dry_run_changeform(self, request, obj, not add)
        finally:
            request.is_dry_run = False
        return fragments.validation(result, request.POST.getlist(fragments.VALIDATE))

    def delete_view(self, request, object_id, extra_context=None):
        """The delete confirmation opens in the dialog; the deletion answers with ``HX-Redirect``."""
        return self.htmx_respond(request, super().delete_view(request, object_id, extra_context), fragments.dialog)

    def history_view(self, request, object_id, extra_context=None):
        """The object history opens in the dialog."""
        return self.htmx_respond(request, super().history_view(request, object_id, extra_context), fragments.dialog)

    def user_change_password(self, request, id, form_url=""):
        """The password page of ``UserAdmin``: the admin's media in its head, and errors and moves as on the change form.

        ``htmx_enabled = False`` and ``htmx_page_moves = False`` keep the stock page, without the script. A POST that
        carries ``_validate`` answers 400: the page takes no live validation.
        """
        if fragments.VALIDATE in request.POST:
            return HttpResponseBadRequest("The password page takes no live validation.")
        response = super().user_change_password(request, id, form_url)
        if not (self.htmx_enabled and self.htmx_page_moves):
            return response
        if context := fragments.context(response):
            context.update(admin_htmx_media=self.media, admin_htmx_page=response.template_name)
            response.template_name = "admin_htmx/page_with_media.html"
        invalid = context.get("form") and context["form"].errors  # an unbound form (GET) has none
        return self.htmx_respond(request, response, fragments.password_errors if invalid else fragments.content)

    def check(self, **kwargs):
        """The admin's own checks, then E003 (live validation without its extra) and E004 (``htmx_preload``)."""
        return [*super().check(**kwargs), *checks.live_validation(self), *checks.preload(self)]

    @property
    def media(self):
        """The admin's media, then htmx and the package's script (its options as data attributes) and stylesheet."""
        media = super().media
        if not self.htmx_enabled:
            return media
        htmx_script = conf.get("HTMX_SCRIPT")
        options = {
            "data-native-actions": ",".join(self.htmx_native_actions),
            "data-admin-root": reverse(f"{self.admin_site.name}:index"),
        }
        if not self.htmx_page_moves:
            options["data-page-moves"] = "off"
        if self.htmx_live_validation:
            options["data-live-validation"] = "on"
        if self.htmx_preload != "press":
            options["data-preload"] = self.htmx_preload
        script = Script("admin_htmx/admin_htmx.js", defer=True, **options)
        js = [htmx_script, script] if htmx_script else [script]
        return media + forms.Media(css={"all": ["admin_htmx/admin_htmx.css"]}, js=js)
