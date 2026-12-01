"""Site options: ``settings.ADMIN_HTMX`` over the defaults below."""

from django.conf import settings

DEFAULTS = {"HTMX_SCRIPT": "django_htmx/htmx-2.min.js"}


def get(name):
    """The value of ``settings.ADMIN_HTMX[name]``, else its default."""
    return getattr(settings, "ADMIN_HTMX", {}).get(name, DEFAULTS[name])
