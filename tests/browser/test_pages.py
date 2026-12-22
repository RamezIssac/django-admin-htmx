"""Page answers: a stock page that comes back to the script is placed in the page region or replaces the document."""

import re

from playwright.sync_api import expect

from tests.conftest import SALES
from tests.testapp.admin import site
from tests.testapp.models import Sales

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
