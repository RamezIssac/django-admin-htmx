import sys
import types

from django.core.checks import run_checks
from django.test import override_settings

from admin_htmx.checks import check_htmx_script, check_middleware
from tests import settings as test_settings
from tests.testapp.admin import live_site, site
from tests.testapp.models import Sales

UPSTREAM = "admin_api_mcp.writes"  # the module of the validation extra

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


def test_e003_fires_without_the_validation_extra(monkeypatch):
    """E003 names the admin that switches live validation on while django-admin-api-mcp is not installed."""
    monkeypatch.setitem(sys.modules, UPSTREAM, None)
    [error] = live_site.get_model_admin(Sales).check()
    assert (error.id, error.obj.__name__) == ("admin_htmx.E003", "LiveSalesAdmin")
    assert error.msg == "htmx_live_validation needs django-admin-api-mcp 0.2 or later, which is not installed."
    assert error.hint == 'Install "django-admin-htmx[validation]", or set htmx_live_validation = False.'
    assert "admin_htmx.E003" in ids(run_checks())


def test_e003_fires_for_a_release_without_the_dry_run(monkeypatch):
    """E003 fires for a django-admin-api-mcp older than 0.2: its ``writes`` module has no ``dry_run_changeform``."""
    monkeypatch.setitem(sys.modules, UPSTREAM, types.ModuleType(UPSTREAM))
    assert ids(live_site.get_model_admin(Sales).check()) == ["admin_htmx.E003"]


def test_e003_clears_with_the_extra_or_with_the_switch_off(monkeypatch):
    """E003 is silent with the extra installed, and for an admin that leaves live validation off without it."""
    assert live_site.get_model_admin(Sales).check() == []
    monkeypatch.setitem(sys.modules, UPSTREAM, None)
    assert site.get_model_admin(Sales).check() == []
