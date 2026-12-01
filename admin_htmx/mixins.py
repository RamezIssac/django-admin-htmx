from django import forms
from django.forms.widgets import Script

from . import conf, fragments


class HtmxAdminMixin:
    """Answers htmx requests to the stock admin views with fragments of their own templates."""

    htmx_enabled = True
    htmx_native_actions = ()

    def htmx_respond(self, request, response, answer=None, *, follow_same_page=False):
        """The htmx answer for one of this admin's responses; the stock response when htmx is disabled."""
        if not self.htmx_enabled:
            return response
        return fragments.respond(request, response, answer, follow_same_page=follow_same_page)

    def changelist_view(self, request, extra_context=None):
        """The changelist; an action's own page (no ``cl`` in its context) keeps the stock response."""
        response = super().changelist_view(request, extra_context)
        listed = "cl" in (getattr(response, "context_data", None) or {})
        return self.htmx_respond(request, response, fragments.content if listed else None, follow_same_page=True)

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        """The add and change form: a saved form answers with ``HX-Redirect``."""
        return self.htmx_respond(request, super().changeform_view(request, object_id, form_url, extra_context))

    @property
    def media(self):
        """The admin's media, then htmx and the package's script and stylesheet."""
        media = super().media
        if not self.htmx_enabled:
            return media
        htmx_script = conf.get("HTMX_SCRIPT")
        script = Script(
            "admin_htmx/admin_htmx.js",
            defer=True,
            **{"data-native-actions": ",".join(self.htmx_native_actions)},
        )
        js = [htmx_script, script] if htmx_script else [script]
        return media + forms.Media(css={"all": ["admin_htmx/admin_htmx.css"]}, js=js)
