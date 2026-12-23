from django import forms
from django.forms.widgets import Script
from django.urls import reverse

from . import conf, fragments


class HtmxAdminMixin:
    """Answers htmx requests to the stock admin views with fragments of their own templates."""

    htmx_enabled = True
    htmx_native_actions = ()
    htmx_page_moves = True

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

        ``_saveasnew`` keeps the stock page: an invalid save-as-new turns the page into an add form.
        """
        response = super().changeform_view(request, object_id, form_url, extra_context)
        if request.method != "POST":
            answer = fragments.content
        elif fragments.context(response).get("errors") and "_saveasnew" not in request.POST:
            answer = fragments.errors
        else:
            answer = None
        return self.htmx_respond(request, response, answer)

    def delete_view(self, request, object_id, extra_context=None):
        """The delete confirmation opens in the dialog; the deletion answers with ``HX-Redirect``."""
        return self.htmx_respond(request, super().delete_view(request, object_id, extra_context), fragments.dialog)

    def history_view(self, request, object_id, extra_context=None):
        """The object history opens in the dialog."""
        return self.htmx_respond(request, super().history_view(request, object_id, extra_context), fragments.dialog)

    def user_change_password(self, request, id, form_url=""):
        """The password page of ``UserAdmin``: the admin's media in its head, and errors and moves as on the change form.

        ``htmx_enabled = False`` and ``htmx_page_moves = False`` keep the stock page, without the script.
        """
        response = super().user_change_password(request, id, form_url)
        if not (self.htmx_enabled and self.htmx_page_moves):
            return response
        if context := fragments.context(response):
            context.update(admin_htmx_media=self.media, admin_htmx_page=response.template_name)
            response.template_name = "admin_htmx/page_with_media.html"
        invalid = context.get("form") and context["form"].errors  # an unbound form (GET) has none
        return self.htmx_respond(request, response, fragments.password_errors if invalid else fragments.content)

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
        script = Script("admin_htmx/admin_htmx.js", defer=True, **options)
        js = [htmx_script, script] if htmx_script else [script]
        return media + forms.Media(css={"all": ["admin_htmx/admin_htmx.css"]}, js=js)
