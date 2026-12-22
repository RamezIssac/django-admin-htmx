import re

from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.contenttypes.models import ContentType
from playwright.sync_api import expect

from tests.browser.conftest import MESSAGES
from tests.conftest import SALES
from tests.testapp.models import Sales

DIALOG = "#admin-htmx-dialog"


def open_dialog(admin, link):
    """Click ``link`` and wait for the dialog to open."""
    admin.page.click(link)
    expect(admin.page.locator(DIALOG)).to_be_visible()


def test_a14_delete_link_opens_the_dialog(admin, data):
    """A14: the Delete link opens the dialog; Esc and "No, take me back" close it; confirm moves to the changelist."""
    sales = data[0]
    admin.goto(f"{SALES}{sales.pk}/change/")
    page = admin.page
    dialog = page.locator(DIALOG)
    open_dialog(admin, "a.deletelink")
    expect(dialog).to_contain_text(f"Are you sure you want to delete the sales “{sales}”?")
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    open_dialog(admin, "a.deletelink")
    dialog.locator(".cancel-link").click()
    expect(dialog).to_be_hidden()
    assert admin.kept
    open_dialog(admin, "a.deletelink")
    dialog.locator("input[type=submit]").click()
    expect(page).to_have_url(re.compile(re.escape(SALES) + "$"))
    expect(page.locator("ul.messagelist")).to_have_text(f"The sales “{sales}” was deleted successfully.")
    expect(page.locator("h1")).to_have_text("Select sales to change")
    expect(dialog).to_be_hidden()
    assert admin.kept
    assert not Sales.objects.filter(pk=sales.pk).exists()


def test_a14_history_link_opens_the_dialog(admin, data):
    """A14: the change form's History link opens the history in the dialog; Esc closes it."""
    admin.goto(f"{SALES}{data[0].pk}/change/")
    open_dialog(admin, "a.historylink")
    expect(admin.page.locator(f"{DIALOG} #change-history")).to_be_visible()
    admin.page.keyboard.press("Escape")
    expect(admin.page.locator(DIALOG)).to_be_hidden()
    assert admin.kept


def test_history_pages_inside_the_dialog(admin, admin_user, data):
    """Paging the history inside the dialog stays in the dialog: its links resolve against the history URL."""
    sales = data[0]
    content_type = ContentType.objects.get_for_model(sales)
    LogEntry.objects.bulk_create(
        LogEntry(user=admin_user, content_type=content_type, object_id=str(sales.pk), action_flag=CHANGE)
        for _ in range(101)
    )
    admin.goto(f"{SALES}{sales.pk}/change/")
    open_dialog(admin, "a.historylink")
    rows = admin.page.locator(f"{DIALOG} #change-history tbody tr")
    expect(rows).to_have_count(100)
    admin.swap(lambda: admin.page.click(f"{DIALOG} .paginator a:text-is('2')"))
    expect(rows).to_have_count(1)
    expect(admin.page.locator(DIALOG)).to_be_visible()
    assert admin.kept


def test_a14_delete_selected_dialog(admin):
    """A14: delete_selected opens the dialog; cancel keeps the selection; confirm refreshes the region in place."""
    admin.goto(SALES)
    page = admin.page
    dialog = page.locator(DIALOG)
    picked = admin.run_action("delete_selected", rows=3)
    expect(dialog).to_contain_text("Are you sure you want to delete the selected sales?")
    dialog.locator(".cancel-link").click()
    expect(dialog).to_be_hidden()
    expect(page.locator("tr input.action-select:checked")).to_have_count(3)
    page.click("button[name=index]")
    expect(dialog).to_be_visible()
    admin.swap(lambda: dialog.locator("input[type=submit]").click())
    expect(page.locator(MESSAGES)).to_have_text("Successfully deleted 3 sales.")
    expect(dialog).to_be_hidden()
    assert admin.kept
    assert not Sales.objects.filter(pk__in=picked).exists()


def test_a15_dialog_name_focus_and_phone_width(admin, data):
    """A15: the dialog is named after the page title, takes the focus, and fits a 390 px viewport."""
    admin.page.set_viewport_size({"width": 390, "height": 844})
    admin.goto(f"{SALES}{data[0].pk}/change/")
    open_dialog(admin, "a.deletelink")
    dialog = admin.page.locator(DIALOG)
    expect(dialog).to_have_attribute("aria-label", "Delete")
    assert dialog.evaluate("d => d.contains(document.activeElement)")
    box = dialog.bounding_box()
    assert box["x"] >= 0
    assert box["x"] + box["width"] <= 390
    assert dialog.evaluate("d => d.scrollWidth <= d.clientWidth")


def test_opt_in_link_opens_the_dialog(admin, data):
    """A link under ``data-admin-htmx="dialog"`` opens its answer in the dialog."""
    admin.goto(SALES)
    admin.page.evaluate(
        "pk => document.querySelector('#changelist').insertAdjacentHTML('afterbegin',"
        " `<a id='opt-in' data-admin-htmx='dialog' href='${pk}/history/'>history</a>`)",
        data[0].pk,
    )
    open_dialog(admin, "#opt-in")
    expect(admin.page.locator(f"{DIALOG} #change-history")).to_be_visible()
    assert admin.kept
