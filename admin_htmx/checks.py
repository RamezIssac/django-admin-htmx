"""System checks for the settings django-admin-htmx depends on."""

from django.apps import apps
from django.conf import settings
from django.core.checks import Error, register

from . import conf

MIDDLEWARE = "django_htmx.middleware.HtmxMiddleware"


@register()
def check_middleware(app_configs, **kwargs):
    """E001: without HtmxMiddleware no request is seen as htmx, and every answer is the stock page."""
    if MIDDLEWARE in settings.MIDDLEWARE:
        return []
    return [Error(f"{MIDDLEWARE} is missing from MIDDLEWARE.", hint=f'Add "{MIDDLEWARE}".', id="admin_htmx.E001")]


@register()
def check_htmx_script(app_configs, **kwargs):
    """E002: ``ADMIN_HTMX["HTMX_SCRIPT"]`` names a static file of django_htmx, which is not installed."""
    script = conf.get("HTMX_SCRIPT")
    if not script or not script.startswith("django_htmx/") or apps.is_installed("django_htmx"):
        return []
    return [
        Error(
            f'ADMIN_HTMX["HTMX_SCRIPT"] is "{script}" and django_htmx is missing from INSTALLED_APPS.',
            hint='Add "django_htmx" to INSTALLED_APPS, or set ADMIN_HTMX["HTMX_SCRIPT"] to None '
            "when the admin pages load htmx 2 themselves.",
            id="admin_htmx.E002",
        )
    ]
