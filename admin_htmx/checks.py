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


def live_validation(model_admin):
    """E003: the admin switches live validation on, and ``admin_api_mcp.writes.dry_run_changeform`` does not import."""
    if not model_admin.htmx_live_validation:
        return []
    try:
        from admin_api_mcp.writes import dry_run_changeform  # noqa: F401
    except ImportError:
        return [
            Error(
                "htmx_live_validation needs django-admin-api-mcp 0.2 or later, which is not installed.",
                hint='Install "django-admin-htmx[validation]", or set htmx_live_validation = False.',
                obj=model_admin.__class__,
                id="admin_htmx.E003",
            )
        ]
    return []


def preload(model_admin):
    """E004: ``htmx_preload`` is none of ``press``, ``hover`` and ``off``."""
    if model_admin.htmx_preload in ("press", "hover", "off"):
        return []
    return [
        Error(
            f"htmx_preload is {model_admin.htmx_preload!r}.",
            hint='Set htmx_preload to "press", "hover" or "off".',
            obj=model_admin.__class__,
            id="admin_htmx.E004",
        )
    ]
