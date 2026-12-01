from django.core.checks import run_checks
from django.test import override_settings

from admin_htmx.checks import check_htmx_script, check_middleware
from tests import settings as test_settings

WITHOUT_MIDDLEWARE = [m for m in test_settings.MIDDLEWARE if "django_htmx" not in m]
WITHOUT_DJANGO_HTMX = [a for a in test_settings.INSTALLED_APPS if a != "django_htmx"]


def ids(errors):
    """The ids of a list of check messages."""
    return [error.id for error in errors]


def test_test_settings_pass_every_check():
    """The test settings raise no admin_htmx message."""
    assert [e for e in run_checks() if e.id.startswith("admin_htmx")] == []


def test_e001_fires_without_the_middleware():
    """E001 names the missing HtmxMiddleware."""
    with override_settings(MIDDLEWARE=WITHOUT_MIDDLEWARE):
        assert ids(check_middleware(None)) == ["admin_htmx.E001"]
        assert "admin_htmx.E001" in ids(run_checks())


def test_e001_clears_with_the_middleware():
    """E001 is silent when HtmxMiddleware is installed."""
    assert check_middleware(None) == []


def test_e002_fires_without_django_htmx():
    """E002: the default HTMX_SCRIPT is a django_htmx static file, and django_htmx is not installed."""
    with override_settings(INSTALLED_APPS=WITHOUT_DJANGO_HTMX):
        assert ids(check_htmx_script(None)) == ["admin_htmx.E002"]


def test_e002_clears_with_django_htmx():
    """E002 is silent when django_htmx is installed."""
    assert check_htmx_script(None) == []


def test_e002_clears_when_the_page_loads_htmx():
    """E002 is silent with ``HTMX_SCRIPT = None``, even without django_htmx."""
    with override_settings(INSTALLED_APPS=WITHOUT_DJANGO_HTMX, ADMIN_HTMX={"HTMX_SCRIPT": None}):
        assert check_htmx_script(None) == []


def test_e002_clears_for_a_script_outside_django_htmx():
    """E002 is silent when HTMX_SCRIPT points to another static file."""
    with override_settings(INSTALLED_APPS=WITHOUT_DJANGO_HTMX, ADMIN_HTMX={"HTMX_SCRIPT": "js/htmx.min.js"}):
        assert check_htmx_script(None) == []
