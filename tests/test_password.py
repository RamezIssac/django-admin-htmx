"""The user password page of ``UserAdmin``: its script, its errors answer and its redirect."""

import pytest
from django.contrib.auth.models import User

from tests.conftest import HX, MOVE
from tests.test_changeform import slots
from tests.testapp.admin import UserAdmin, site
from tests.testapp.models import Sales

SCRIPT = '<script src="/static/admin_htmx/admin_htmx.js" data-admin-root="/admin/" data-native-actions="" defer>'
TYPED = "Typed-Secret-417"
VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 20}},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


@pytest.fixture
def target(db):
    """A user whose password the admin changes, and the URL of its password page."""
    user = User.objects.create_user("target", password="old-password-1")
    return user, f"/admin/auth/user/{user.pk}/password/"


def change(**fields):
    """POST data of the password form: a usable password typed twice."""
    return {"usable_password": "true", "password1": TYPED, "password2": TYPED, "set-password": "1", **fields}


def test_page_prints_the_script_in_its_head(admin_client, target):
    """The page load and the page answer carry htmx and the package's script in ``<head>``, once."""
    for headers in ({}, MOVE):
        page = admin_client.get(target[1], headers=headers).content.decode()
        assert page.count(SCRIPT) == 1
        assert (
            page.index('<script src="/static/django_htmx/htmx-2.min.js">') < page.index(SCRIPT) < page.index("</head>")
        )
        assert '<form method="post" id="user_form">' in page


def test_content_answer(admin_client, target):
    """A request for ``#content-main`` gets the content block of the page."""
    response = admin_client.get(target[1], headers=HX)
    assert response["X-Admin-Htmx"] == "content"
    assert response.content.decode().startswith("<title>Change password: target | ")


def test_invalid_post_answers_with_errors_only(admin_client, target):
    """An invalid form gets the errors answer: the note and one slot per field, no typed password."""
    user, url = target
    response = admin_client.post(url, change(password2="Other-Secret-938"), headers=HX)
    assert response["X-Admin-Htmx"] == "errors"
    assert slots(response) == {
        "errors-__note__": ("", "Please correct the error below."),
        "errors-password2": ("id_password2", "The two password fields didn’t match."),
    }
    sent = response.content.decode() + str(response.headers)
    assert TYPED not in sent and "Other-Secret-938" not in sent
    user.refresh_from_db()
    assert user.check_password("old-password-1")


def test_two_messages_on_one_field_count_as_one_error(admin_client, target, settings):
    """The note counts fields, as the stock page does: one field with two messages reads singular."""
    settings.AUTH_PASSWORD_VALIDATORS = VALIDATORS
    response = admin_client.post(target[1], change(password1="1234", password2="1234"), headers=HX)
    found = slots(response)
    assert found["errors-__note__"] == ("", "Please correct the error below.")
    assert list(found) == ["errors-__note__", "errors-password2"]
    assert response.content.decode().count("<li>") == 2


def test_saved_password_answers_hx_redirect(admin_client, target):
    """A saved password answers ``HX-Redirect`` to the user's change form, where the message waits."""
    user, url = target
    response = admin_client.post(url, change(), headers=HX)
    assert response["HX-Redirect"] == f"/admin/auth/user/{user.pk}/change/"
    user.refresh_from_db()
    assert user.check_password(TYPED)
    page = admin_client.get(response["HX-Redirect"]).content.decode()
    assert "Password changed successfully." in page


def test_page_requests_and_popups_get_the_stock_page(admin_client, target):
    """An invalid POST without htmx, and one from a popup, get the stock page with its errors printed."""
    url = target[1]
    for path, headers in ((url, {}), (f"{url}?_popup=1", HX)):
        response = admin_client.post(path, change(password2="x"), headers=headers)
        assert "X-Admin-Htmx" not in response
        assert 'class="errornote"' in response.content.decode()


@pytest.mark.parametrize("switch", ["htmx_enabled", "htmx_page_moves"])
def test_switched_off_keeps_the_stock_page(admin_client, target, monkeypatch, switch):
    """``htmx_enabled = False`` and ``htmx_page_moves = False`` keep the stock page and its stock answers."""
    monkeypatch.setattr(site.get_model_admin(User), switch, False)
    url = target[1]
    assert "admin_htmx" not in admin_client.get(url).content.decode()
    response = admin_client.post(url, change(password2="x"), headers=HX)
    assert "X-Admin-Htmx" not in response
    assert "HX-Request" not in response["Vary"]


def test_own_template_is_kept(admin_client, target, monkeypatch):
    """A ``change_user_password_template`` of the project stays the page's template, with the script added."""
    monkeypatch.setattr(UserAdmin, "change_user_password_template", "testapp/password_page.html", raising=False)
    page = admin_client.get(target[1]).content.decode()
    assert "Project password page" in page
    assert page.count(SCRIPT) == 1


def test_admin_without_a_password_view_is_untouched(data):
    """An admin without ``user_change_password`` gets no password URL, and the mixin's method has no view to call."""
    sales = site.get_model_admin(Sales)
    assert not [url for url in sales.get_urls() if "password" in str(url.pattern)]
    with pytest.raises(AttributeError):
        sales.user_change_password(None, data[0].pk)


def test_form_url_reaches_the_form(rf, admin_user, target):
    """A ``form_url`` passed to the view becomes the form's ``action``."""
    user, url = target
    request = rf.get(url)
    request.user = admin_user
    response = site.get_model_admin(User).user_change_password(request, str(user.pk), "/elsewhere/")
    assert 'action="/elsewhere/"' in response.render().content.decode()
