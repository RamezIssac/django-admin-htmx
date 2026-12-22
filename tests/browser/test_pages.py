"""Page answers: a stock page that comes back to the script is placed in the page region or replaces the document."""

import re

import pytest
from django.contrib.auth.models import Group, User
from playwright.sync_api import expect

from tests.browser.conftest import MESSAGES
from tests.conftest import CLIENTS, DELIVERIES, SALES
from tests.testapp.admin import site
from tests.testapp.models import Client, Delivery, Sales

ITEMS = "#items-group tbody tr.form-row:not(.empty-form)"


def open_with_a_bad_date(admin, sales):
    """Open the change form of ``sales`` and type a bad date."""
    admin.goto(f"{SALES}{sales.pk}/change/")
    admin.page.fill("#id_date", "no")


def test_page_answer_is_placed_in_the_page_region(admin, data):
    """An invalid save as new shows the add form in place: title, heading, errors and widgets, with no new entry."""
    page = admin.page
    open_with_a_bad_date(admin, data[0])
    entries = page.evaluate("history.length")
    admin.swap(lambda: page.click("[name=_saveasnew]"))
    expect(page).to_have_title(re.compile(r"Add sales \| Django site admin$"))
    expect(page.locator("h1")).to_have_text("Add sales")
    expect(page.locator(".field-date ul.errorlist")).to_have_text("Enter a valid date.")
    expect(page.locator(".field-date .datetimeshortcuts")).to_have_count(1)
    expect(page.locator(ITEMS)).to_have_count(3)
    page.click("#items-group .add-row a")
    expect(page.locator(ITEMS)).to_have_count(4)
    assert admin.kept
    assert page.url.endswith(f"{SALES}{data[0].pk}/change/")
    assert page.evaluate("history.length") == entries


def test_stylesheets_load_before_the_region_is_placed(admin, data):
    """A stylesheet of the fetched page that the document lacks is loaded when the region arrives."""
    open_with_a_bad_date(admin, data[0])
    page = admin.page
    page.evaluate(
        """() => {
            const forms = () => document.querySelector('link[href*="css/forms.css"]');
            forms().remove();
            addEventListener("htmx:load", (e) => {
                if (e.target.id === "content-start") window.__sheet = Boolean(forms() && forms().sheet);
            });
        }"""
    )
    admin.swap(lambda: page.click("[name=_saveasnew]"))
    assert page.evaluate("window.__sheet") is True
    assert admin.kept


def test_page_moves_off_replaces_the_document(admin, data, monkeypatch):
    """With ``htmx_page_moves = False`` a page answer replaces the document, as without a page region."""
    monkeypatch.setattr(site.get_model_admin(Sales), "htmx_page_moves", False)
    open_with_a_bad_date(admin, data[0])
    admin.page.click("[name=_saveasnew]")
    expect(admin.page.locator("h1")).to_have_text("Add sales")
    expect(admin.page.locator(".field-date ul.errorlist")).to_have_text("Enter a valid date.")
    assert not admin.kept


def test_theme_without_a_page_region_replaces_the_document(admin, data):
    """A document without ``#content-start`` gets a page answer as a new document."""
    open_with_a_bad_date(admin, data[0])
    page = admin.page
    page.evaluate("document.querySelector('#content-start').removeAttribute('id')")
    page.click("[name=_saveasnew]")
    expect(page.locator("h1")).to_have_text("Add sales")
    assert not admin.kept


@pytest.mark.parametrize(
    ("button", "heading", "message", "entries"),
    [
        ("_save", "Select delivery to change", "was changed successfully.", 1),
        ("_continue", "Change delivery", "You may edit it again below.", 0),
        ("_addanother", "Add delivery", "You may add another delivery below.", 1),
    ],
)
def test_save_options_move_without_a_page_load(admin, data, button, heading, message, entries):
    """Each save option shows its destination in place, at the top, with the message and the history of a page load."""
    delivery = Delivery.objects.first()
    admin.page.set_viewport_size({"width": 1280, "height": 300})
    admin.goto(f"{DELIVERIES}{delivery.pk}/change/")
    page = admin.page
    before = page.evaluate("history.length")
    page.fill("#id_due", "2025-12-24")
    page.evaluate("scrollTo(0, document.body.scrollHeight)")
    assert page.evaluate("scrollY") > 0
    admin.swap(lambda: page.click(f"[name={button}]"))
    expect(page.locator("h1")).to_have_text(heading)
    expect(page.locator(MESSAGES)).to_contain_text(message)
    assert admin.kept
    assert page.evaluate("scrollY") == 0
    assert page.evaluate("history.length") == before + entries
    delivery.refresh_from_db()
    assert str(delivery.due) == "2025-12-24"


def test_form_widgets_work_after_save_and_continue(admin, data):
    """The form placed after "Save and continue editing" has its date shortcuts and inline rows, and saves again."""
    sales = data[0]
    admin.goto(f"{SALES}{sales.pk}/change/")
    page = admin.page
    admin.swap(lambda: page.click("[name=_continue]"))
    expect(page.locator(".field-date .datetimeshortcuts")).to_have_count(1)
    expect(page.locator("#items-group .add-row a")).to_have_count(1)
    page.click("#items-group .add-row a")
    page.fill("#id_items-3-product", "added")
    admin.swap(lambda: page.click("[name=_continue]"))
    expect(page.locator(ITEMS)).to_have_count(4)
    assert sales.items.filter(product="added").exists()
    assert admin.kept


def test_filter_horizontal_works_after_save_and_continue(admin):
    """The user form placed after a save has both ``filter_horizontal`` widgets, and a chosen group is saved."""
    group = Group.objects.create(name="buyers")
    user = User.objects.create_user("carol", password="pw")
    admin.goto(f"/admin/auth/user/{user.pk}/change/")
    page = admin.page
    admin.swap(lambda: page.click("[name=_continue]"))
    expect(page.locator(".selector")).to_have_count(2)
    page.select_option("#id_groups_from", str(group.pk))
    page.click("#id_groups_add")
    admin.swap(lambda: page.click("[name=_continue]"))
    expect(page.locator("#id_groups_to option")).to_have_count(1)
    assert list(user.groups.all()) == [group]
    assert admin.kept


def test_save_as_new_moves_to_the_new_object(admin, data):
    """A valid "Save as new" shows the change form of the copy in place."""
    client = Client.objects.first()
    admin.goto(f"{CLIENTS}{client.pk}/change/")
    page = admin.page
    page.fill("#id_name", "Copy")
    admin.swap(lambda: page.click("[name=_saveasnew]"))
    copy = Client.objects.get(name="Copy")
    expect(page.locator(MESSAGES)).to_contain_text("was added successfully")
    assert page.url.endswith(f"{CLIENTS}{copy.pk}/change/")
    assert admin.kept


def test_page_moves_off_saves_with_a_page_load(admin, data, monkeypatch):
    """With ``htmx_page_moves = False`` a saved form loads its destination as a page."""
    monkeypatch.setattr(site.get_model_admin(Sales), "htmx_page_moves", False)
    admin.goto(f"{SALES}{data[0].pk}/change/")
    with admin.page.expect_navigation():
        admin.page.click("[name=_save]")
    expect(admin.page.locator("ul.messagelist")).to_contain_text("was changed successfully")
    assert not admin.kept
