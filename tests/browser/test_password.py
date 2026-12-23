"""The user password page: reached, answered and left by page moves, its errors placed without a page load."""

import pytest
from django.conf import settings
from django.contrib.auth.models import User
from playwright.sync_api import expect

from tests.browser.conftest import MESSAGES
from tests.testapp.admin import site

LINK = "a[href$='password/']"
TYPED = "Typed-Secret-417"
HEADING = "h1, .page-title"  # the stock theme and django-jazzy-tabler
SUBMIT = "#user_form [type=submit]:not([name=unset-password])"
NO_CHOICE = pytest.mark.xfail(
    "jazzy_tabler" in settings.INSTALLED_APPS,
    reason="django-jazzy-tabler 0.4.2 prints no usable_password choice and no unset-password button",
    strict=True,
)


@pytest.fixture
def target(transactional_db):
    """A user whose password the admin changes."""
    return User.objects.create_user("target", password="old-password-1")


def change_form(user):
    """The URL of ``user``'s change form."""
    return f"/admin/auth/user/{user.pk}/change/"


def test_password_page_moves_and_answers_errors(admin, target):
    """From the change form to the password page and back after the save, with an errors answer between, no load."""
    page = admin.page
    admin.goto(change_form(target))
    admin.swap(lambda: page.click(LINK))
    expect(page.locator(HEADING).first).to_have_text("Change password: target")
    assert page.url.endswith(f"/admin/auth/user/{target.pk}/password/")
    page.fill("#id_password1", TYPED)
    page.fill("#id_password2", "Other-Secret-938")
    admin.swap(lambda: page.click(SUBMIT))
    expect(page.locator("#errors-password2")).to_have_text("The two password fields didn’t match.")
    expect(page.locator("#errors-__note__")).to_have_text("Please correct the error below.")
    expect(page.locator("#id_password1")).to_have_value(TYPED)
    page.fill("#id_password2", TYPED)
    admin.swap(lambda: page.click(SUBMIT))
    expect(page.locator(MESSAGES)).to_have_text("Password changed successfully.")
    assert page.url.endswith(change_form(target))
    admin.swap(page.go_back)
    expect(page.locator(HEADING).first).to_have_text("Change password: target")
    assert admin.kept
    target.refresh_from_db()
    assert target.check_password(TYPED)


@NO_CHOICE
def test_usable_choice_hides_the_password_rows_after_a_move(admin, target):
    """The usable or unusable choice of Django 5.1 and later works on a placed page."""
    page = admin.page
    admin.goto(change_form(target))
    admin.swap(lambda: page.click(LINK))
    page.check("#id_usable_password input[value=false]")
    expect(page.locator(".field-password1")).to_be_hidden()
    expect(page.locator("[name=set-password]")).to_be_hidden()
    page.check("#id_usable_password input[value=true]")
    expect(page.locator(".field-password1")).to_be_visible()
    expect(page.locator("[name=unset-password]")).to_be_hidden()
    assert admin.kept


@NO_CHOICE
def test_disabling_the_password_moves_to_the_change_form(admin, target):
    """The unusable choice and its button save, and the page of a user without a password offers to set one."""
    page = admin.page
    admin.goto(f"/admin/auth/user/{target.pk}/password/")
    page.check("#id_usable_password input[value=false]")
    admin.swap(lambda: page.click("[name=unset-password]"))
    expect(page.locator(MESSAGES)).to_have_text("Password-based authentication was disabled.")
    admin.swap(lambda: page.click(LINK))
    expect(page.locator(HEADING).first).to_have_text("Set password: target")
    assert admin.kept
    target.refresh_from_db()
    assert not target.has_usable_password()


def test_own_password_keeps_the_session(admin, admin_user):
    """Changing one's own password moves to the change form, still logged in."""
    page = admin.page
    admin.goto(f"/admin/auth/user/{admin_user.pk}/password/")
    page.fill("#id_password1", TYPED)
    page.fill("#id_password2", TYPED)
    admin.swap(lambda: page.click(SUBMIT))
    expect(page.locator(MESSAGES)).to_have_text("Password changed successfully.")
    expect(page.locator(HEADING).first).to_have_text("Change user")
    assert admin.kept


def test_off_attribute_on_the_link_loads_the_page(admin, target):
    """``data-admin-htmx="off"`` on the password link leaves the move to the browser."""
    page = admin.page
    admin.goto(change_form(target))
    page.locator(LINK).evaluate("el => el.setAttribute('data-admin-htmx', 'off')")
    page.click(LINK)
    expect(page.locator(HEADING).first).to_have_text("Change password: target")
    assert not admin.kept


def test_off_attribute_on_the_form_posts_natively(admin, target):
    """``data-admin-htmx="off"`` on the password form leaves the submit to the browser: the stock page prints errors."""
    page = admin.page
    admin.goto(f"/admin/auth/user/{target.pk}/password/")
    page.locator("#user_form").evaluate("el => el.setAttribute('data-admin-htmx', 'off')")
    page.fill("#id_password1", TYPED)
    page.click(SUBMIT)
    expect(page.locator("#user_form ul.errorlist")).to_be_visible()
    assert not admin.kept


def test_page_moves_off_keeps_page_loads(admin, target, monkeypatch):
    """With ``htmx_page_moves = False`` the page carries no script: the link and the submit load pages."""
    monkeypatch.setattr(site.get_model_admin(User), "htmx_page_moves", False)
    page = admin.page
    admin.goto(change_form(target))
    page.click(LINK)
    expect(page.locator(HEADING).first).to_have_text("Change password: target")
    assert not admin.kept
    assert page.locator("script[src*='admin_htmx.js']").count() == 0
    admin.goto(f"/admin/auth/user/{target.pk}/password/")
    page.fill("#id_password1", TYPED)
    page.click(SUBMIT)
    expect(page.locator("#user_form ul.errorlist")).to_be_visible()
    assert not admin.kept
