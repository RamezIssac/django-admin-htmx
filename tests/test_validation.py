"""Live validation: a POST that carries ``_validate`` answers with the errors of the named fields and saves nothing."""

import pytest
from django import forms
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Permission, User
from django.contrib.messages import get_messages
from django.test.client import Client as DjangoClient

from admin_htmx import fragments
from tests.conftest import HX, LIVE, SALES, slots
from tests.testapp.admin import live_site
from tests.testapp.models import Client, Sales
from tests.testapp.seed import sales_form

pytestmark = pytest.mark.usefixtures("data")
SALES_ADMIN = live_site.get_model_admin(Sales)


def check(client, url, *names, **fields):
    """POST the sales form to ``url`` as a live validation of the fields ``names``."""
    items = fields.pop("items", ())
    return client.post(url, {**sales_form(Client.objects.first().pk, *items, **fields), "_validate": names}, headers=HX)


def staff(name, *codenames):
    """A logged-in client of the new staff user ``name`` with the permissions ``codenames``."""
    user = User.objects.create_user(name, password="pw", is_staff=True)
    user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
    client = DjangoClient()
    client.force_login(user)
    return client


def test_a26_bad_field_answers_its_error_only(admin_client, data):
    """A26: one element for the named field; the other errors of the form stay out, and no note or event travels."""
    response = check(admin_client, f"{LIVE}{data[0].pk}/change/", "date", date="no", slug="bad", value="x")
    assert response.status_code == 200
    assert slots(response) == {"errors-date": ("id_date", "Enter a valid date.")}
    assert response["X-Admin-Htmx"] == "errors"
    assert response["HX-Reswap"] == "none"
    assert response["HX-Push-Url"] == "false"
    assert "HX-Trigger" not in response


def test_a26_good_field_answers_an_empty_element(admin_client, data):
    """A26: a valid field answers with its element empty, whatever the rest of the form holds."""
    response = check(admin_client, f"{LIVE}add/", "date", date="2025-02-03", slug="bad", value="x")
    assert response.content.decode() == '<div id="errors-date" data-anchor="id_date" hx-swap-oob="innerHTML"></div>'


def test_several_names_answer_one_element_each(admin_client, data):
    """Each name of ``_validate`` gets its element; a name no field owns gets none."""
    response = check(admin_client, f"{LIVE}add/", "date", "value", "missing", date="no", value="1")
    assert slots(response) == {"errors-date": ("id_date", "Enter a valid date."), "errors-value": ("id_value", "")}


def test_inline_row_field_and_an_untouched_extra_row(admin_client, data):
    """A field of an inline row answers under its prefixed name; a row left at its defaults has no errors."""
    url = f"{LIVE}{data[0].pk}/change/"
    response = check(admin_client, url, "items-0-quantity", items=[("A", "-5", "1")])
    error = "Ensure this value is greater than or equal to 0."
    assert slots(response) == {"errors-items-0-quantity": ("id_items-0-quantity", error)}
    response = check(admin_client, url, "items-0-product", items=[("", "1", "0")])
    assert slots(response) == {"errors-items-0-product": ("id_items-0-product", "")}
    response = check(admin_client, url, "items-0-product", items=[("", "2", "0")])
    assert slots(response) == {"errors-items-0-product": ("id_items-0-product", "This field is required.")}


def test_field_with_several_inputs_answers_to_each_input_name():
    """A split date and time has the inputs ``when_0`` and ``when_1``: each names the field, and a longer name none."""

    class Form(forms.Form):
        """A form with a field of two inputs."""

        when = forms.SplitDateTimeField()

    form = Form({"when_0": "no", "when_1": "10:00"})
    result = type("Result", (), {"form": form, "formsets": []})
    for name in ("when", "when_0", "when_1"):
        [(slot, anchor, errors)] = fragments.field_errors(result, {name})
        assert (slot, anchor, list(errors)) == ("when", "id_when_0", ["Enter a valid date."])
    assert list(fragments.field_errors(result, {"when_2", "whe"})) == []


def test_a27_nothing_is_saved_logged_or_said(admin_client, data, monkeypatch):
    """A27: a check of a valid form saves no object and no inline row, writes no LogEntry and adds no message."""
    monkeypatch.setattr(type(SALES_ADMIN), "save_model", None)
    sales, logs = Sales.objects.count(), LogEntry.objects.count()
    for url in (f"{LIVE}add/", f"{LIVE}{data[0].pk}/change/"):
        response = check(admin_client, url, "slug", slug="S-901", items=[("A", "1", "1")], _save="1")
        assert slots(response) == {"errors-slug": ("id_slug", "")}
        assert list(get_messages(response.wsgi_request)) == []
    data[0].refresh_from_db()
    assert (Sales.objects.count(), LogEntry.objects.count(), data[0].slug) == (sales, logs, "S-001")
    assert data[0].items.count() == 3


def test_a27_the_admins_own_validation_runs_as_a_dry_run(admin_client, data, monkeypatch):
    """A27: ``validate_changeform`` of the admin is used, sees ``request.is_dry_run``, and its writes are undone."""
    seen = []

    def validate(request, obj, change):
        """Write a row, record the call, and fail the slug."""
        Client.objects.create(name="written during the check")
        seen.append((request.is_dry_run, obj, change))
        return type("Result", (), {"form": SALES_ADMIN.get_form(request)({"slug": ""}), "formsets": []})

    monkeypatch.setattr(type(SALES_ADMIN), "validate_changeform", staticmethod(validate), raising=False)
    response = check(admin_client, f"{LIVE}{data[0].pk}/change/", "slug")
    assert slots(response) == {"errors-slug": ("id_slug", "This field is required.")}
    assert seen == [(True, data[0], True)]
    assert response.wsgi_request.is_dry_run is False
    assert not Client.objects.filter(name="written during the check").exists()


def test_a28_no_permission_answers_403(data):
    """A28, X5: a user who may view but not change gets 403 on the change form, and one without add on the add form."""
    viewer, editor = staff("viewer", "view_sales"), staff("editor", "change_sales")
    change, add = f"{LIVE}{data[0].pk}/change/", f"{LIVE}add/"
    statuses = [check(client, url, "date").status_code for client in (viewer, editor) for url in (change, add)]
    assert statuses == [403, 403, 200, 403]


def test_missing_object_answers_404(admin_client):
    """A check of an object that does not exist answers 404 and adds no message."""
    response = check(admin_client, f"{LIVE}999999/change/", "date")
    assert response.status_code == 404
    assert list(get_messages(response.wsgi_request)) == []


@pytest.mark.parametrize("url", [f"{SALES}add/", "/live/auth/group/add/"])
def test_a28_switched_off_answers_400_and_saves_nothing(admin_client, url):
    """A28: with live validation off, or htmx off, a valid POST that carries ``_validate`` answers 400 and saves nothing."""
    sales = Sales.objects.count()
    response = check(admin_client, url, "slug", name="buyers", _save="1")
    assert response.status_code == 400
    assert Sales.objects.count() == sales
    assert not response.wsgi_request.user.groups.model.objects.exists()


@pytest.mark.parametrize("root", ["/admin", "/live"])
def test_password_page_takes_no_check(admin_client, admin_user, root):
    """D17: a valid POST of the user password page that carries ``_validate`` answers 400 and the password stays."""
    typed = "Typed-Secret-417"
    form = {"password1": typed, "password2": typed, "usable_password": "true", "_validate": "password1"}
    response = admin_client.post(f"{root}/auth/user/{admin_user.pk}/password/", form, headers=HX)
    assert (response.status_code, response.content) == (400, b"The password page takes no live validation.")
    admin_user.refresh_from_db()
    assert not admin_user.check_password(typed)


def test_a_check_saves_nothing_without_the_htmx_header(admin_client, data):
    """A POST that carries ``_validate`` is a check for any client: a page request with a valid form saves nothing."""
    sales = Sales.objects.count()
    form = {**sales_form(data[0].client_id, _save="1"), "_validate": "slug"}
    response = admin_client.post(f"{LIVE}add/", form)
    assert response["X-Admin-Htmx"] == "errors"
    assert Sales.objects.count() == sales


def test_a_check_needs_the_csrf_token(admin_user, data, settings):
    """A check without the CSRF token answers 403, with or without the CSRF middleware."""
    client = DjangoClient(enforce_csrf_checks=True)
    client.force_login(admin_user)
    assert check(client, f"{LIVE}add/", "date").status_code == 403
    settings.MIDDLEWARE = [m for m in settings.MIDDLEWARE if "csrf" not in m]
    assert check(client, f"{LIVE}add/", "date").status_code == 403


def test_media_names_the_switch(admin_client):
    """The script tag carries ``data-live-validation="on"`` for an admin with the switch, and nothing without it."""
    assert 'data-live-validation="on"' in admin_client.get(f"{LIVE}add/").content.decode()
    assert "data-live-validation" not in admin_client.get(f"{SALES}add/").content.decode()


def test_e11_the_measured_check_answers_one_field_in_300_bytes(django_db_reset_sequences, admin_client, data):
    """E11: the live validation row of the measure script is the page of the invalid form against a check's answer.

    The script names the first seeded sale, 1, hence the reset sequences.
    """
    from scripts.measure_fragments import interactions

    label, request = interactions(admin_client)[-1]
    page, check = request({}), request(HX)
    assert label == "Live validation of one field, against the invalid form's page (errors)"
    assert (page.status_code, "X-Admin-Htmx" in page, b"<html" in page.content) == (200, False, True)
    assert (check.status_code, check["X-Admin-Htmx"], list(slots(check))) == (200, "errors", ["errors-date"])
    assert len(check.content) <= 300
    assert check.wsgi_request.headers["HX-Request"] == "true"  # sent as the script sends it
