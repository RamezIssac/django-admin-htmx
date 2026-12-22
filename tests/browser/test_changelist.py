import re

from playwright.sync_api import expect

from tests.browser.conftest import MESSAGES
from tests.conftest import DELIVERIES, SALES
from tests.testapp.admin import site
from tests.testapp.models import Delivery, Sales

ROWS = "#result_list tbody tr"


def test_a8_sort_filter_page_search_and_date_hierarchy(admin):
    """A8: each changelist control swaps the region in place and the address bar follows."""
    admin.goto(SALES)
    page = admin.page
    admin.swap(lambda: page.click("#result_list thead th.column-slug a"))
    assert "o=1" in admin.query
    admin.swap(lambda: page.click("#changelist-filter a:text-is('Draft')"))
    assert "status__exact=draft" in admin.query
    admin.swap(lambda: page.click(".paginator a:text-is('2')"))
    assert "p=2" in admin.query
    page.fill("#searchbar", "S-1")
    admin.swap(lambda: page.press("#searchbar", "Enter"))
    assert "q=S-1" in admin.query
    expect(page.locator("#searchbar")).to_have_value("S-1")
    admin.swap(lambda: page.click(".toplinks a:text-is('2024')"))
    assert "date__year=2024" in admin.query
    matching = Sales.objects.filter(slug__startswith="S-1", status="draft", date__year=2024).count()
    expect(page.locator(ROWS)).to_have_count(matching)
    assert admin.kept


def answers_of(page):
    """The list that collects ``(HX-Target sent, X-Admin-Htmx received)`` of each XHR of ``page``, redirects followed."""
    seen = []

    def collect(response):
        """Record a final XHR response with the target its first request named."""
        first = response.request.redirected_from or response.request
        if first.resource_type == "xhr" and response.status < 300:
            seen.append((first.headers.get("hx-target"), response.headers.get("x-admin-htmx")))

    page.on("response", collect)
    return seen


def test_changelist_controls_place_the_page_region(admin):
    """A sort and an action get the stock page: the heading follows and the Add link carries the filters."""
    admin.goto(SALES)
    page = admin.page
    seen = answers_of(page)
    admin.swap(lambda: page.click("#result_list thead th.column-slug a"))
    expect(page.locator(".object-tools a.addlink")).to_have_attribute("href", re.compile(r"_changelist_filters=o%3D1$"))
    admin.swap(lambda: admin.run_action("mark_posted"))
    expect(page.locator(MESSAGES)).to_have_text("2 posted.")
    assert set(seen) == {("content-start", None)}
    assert admin.kept


def test_changelist_controls_without_page_moves_get_content_answers(admin, monkeypatch):
    """With ``htmx_page_moves = False`` a sort and an action swap the content region from content answers."""
    monkeypatch.setattr(site.get_model_admin(Sales), "htmx_page_moves", False)
    admin.goto(SALES)
    page = admin.page
    seen = answers_of(page)
    admin.swap(lambda: page.click("#result_list thead th.column-slug a"))
    assert "o=1" in admin.query
    admin.swap(lambda: admin.run_action("mark_posted"))
    expect(page.locator(MESSAGES)).to_have_text("2 posted.")
    assert set(seen) == {("content-main", "content")}
    assert admin.kept


def test_changelist_control_keeps_the_scroll_position(admin):
    """A control of the page leaves the scroll where it is; with the content scrolled away, its top comes into view."""
    admin.goto(SALES)
    page = admin.page
    page.evaluate("scrollTo(0, 40)")
    admin.swap(lambda: page.click("#result_list thead th.column-slug a"))
    assert page.evaluate("scrollY") == 40
    page.evaluate("scrollTo(0, document.body.scrollHeight)")
    admin.swap(lambda: page.click(".paginator a:text-is('2')"))
    assert page.evaluate("document.querySelector('#content-main').getBoundingClientRect().top") == 0


def test_a8_action_runs_in_place(admin):
    """A8: an action returning None refreshes the region with its message."""
    admin.goto(SALES)
    picked = []
    admin.swap(lambda: picked.extend(admin.run_action("mark_posted")))
    expect(admin.page.locator(MESSAGES)).to_have_text("2 posted.")
    assert admin.kept
    assert Sales.objects.filter(pk__in=picked, status="posted").count() == 2


def test_a8_list_editable_save_and_widgets_after_a_swap(admin):
    """A8: after a swap, list_editable rows keep their date shortcuts and autocomplete widgets, and Save saves."""
    admin.goto(DELIVERIES)
    page = admin.page
    admin.swap(lambda: page.click(".paginator a:text-is('2')"))
    expect(page.locator(ROWS)).to_have_count(10)
    expect(page.locator("#result_list .datetimeshortcuts")).to_have_count(10)
    expect(page.locator("#result_list .select2-container")).to_have_count(10)
    page.locator("#result_list .datetimeshortcuts a:text-is('Today')").first.click()
    picked = page.input_value("#id_form-0-due")
    pk = page.input_value("#id_form-0-id")
    admin.swap(lambda: page.click("input[name=_save]"))
    expect(page.locator(MESSAGES)).to_have_text("1 delivery was changed successfully.")
    assert str(Delivery.objects.get(pk=pk).due) == picked
    assert admin.kept


def test_a8_answer_updates_the_page_title(admin):
    """A8: an invalid list_editable save marks the page title with "Error:", the heading stays in place."""
    admin.goto(DELIVERIES)
    page = admin.page
    expect(page).to_have_title("Select delivery to change | Django site admin")
    page.fill("#id_form-0-due", "not a date")
    admin.swap(lambda: page.click("input[name=_save]"))
    expect(page).to_have_title("Error: Select delivery to change | Django site admin")
    expect(page.locator("h1")).to_have_text("Select delivery to change")
    assert admin.kept


def test_a8_row_link_shows_the_change_form_in_place(admin):
    """A8: a row link shows the change form without a page load, with its own title, heading and history entry."""
    admin.goto(SALES)
    entries = admin.page.evaluate("history.length")
    admin.swap(lambda: admin.page.locator("#result_list tbody tr a[href*='/change/']").first.click())
    expect(admin.page).to_have_title(re.compile(r"\| Change sales \| Django site admin$"))
    expect(admin.page.locator("h1")).to_have_text("Change sales")
    assert admin.kept
    assert admin.page.url.endswith("/change/")
    assert admin.page.evaluate("history.length") == entries + 1


def test_a8_back_shows_the_previous_url(admin):
    """A8: Back after two swaps shows the list of the previous address, fetched again, without a page load."""
    admin.goto(SALES)
    page = admin.page
    admin.swap(lambda: page.click("#result_list thead th.column-slug a"))
    sorted_query = admin.query
    admin.swap(lambda: page.click("#changelist-filter a:text-is('Draft')"))
    admin.swap(page.go_back)
    assert admin.query == sorted_query
    expect(page.locator(ROWS)).to_have_count(100)
    assert admin.kept


def test_a8_back_reloads_without_a_page_region(admin):
    """A8: in a document without ``#content-start`` Back after two swaps loads the previous address as a page."""
    admin.goto(SALES)
    page = admin.page
    page.evaluate("document.querySelector('#content-start').removeAttribute('id')")
    admin.swap(lambda: page.click("#result_list thead th.column-slug a"))
    sorted_query = admin.query
    admin.swap(lambda: page.click("#changelist-filter a:text-is('Draft')"))
    page.go_back()
    page.wait_for_function("window.__marker === undefined")
    assert admin.query == sorted_query
    expect(page.locator(ROWS)).to_have_count(100)


def test_a8_row_selection_after_a_swap(admin):
    """A8: ticking rows, select-all and "select all N" work on swapped rows."""
    admin.goto(SALES)
    page = admin.page
    admin.swap(lambda: page.click("#result_list thead th.column-slug a"))
    for box in page.locator("tr input.action-select").all()[:2]:
        box.check()
    counter = page.locator("span.action-counter")
    expect(counter).to_have_text("2 of 100 selected")
    page.check("#action-toggle")
    expect(counter).to_have_text("100 of 100 selected")
    page.click("div.actions span.question a")
    expect(page.locator("div.actions span.clear")).to_be_visible()
    assert admin.kept


def test_a8_collapsed_filter_stays_collapsed(admin):
    """A8: a filter collapsed before a swap is still collapsed after it."""
    admin.goto(SALES)
    page = admin.page
    page.click("#changelist-filter details[data-filter-title=status] summary")
    admin.swap(lambda: page.click("#result_list thead th.column-slug a"))
    expect(page.locator("details[data-filter-title=status]")).not_to_have_attribute("open", "")
    expect(page.locator("details[data-filter-title=client]")).to_have_attribute("open", "")
    assert admin.kept


def test_a9_native_action_downloads_the_file(admin):
    """A9: an action listed in htmx_native_actions submits as a page request and downloads its file."""
    admin.goto(SALES)
    with admin.page.expect_download() as download:
        admin.run_action("export_csv")
    assert download.value.suggested_filename == "sales.csv"


def test_a9_unlisted_file_action_shows_a_notice(admin, monkeypatch):
    """A9: a file-returning action not listed leaves the page intact and names the setting."""
    monkeypatch.setattr(site.get_model_admin(Sales), "htmx_native_actions", ())
    admin.goto(SALES)
    admin.run_action("export_csv")
    expect(admin.page.locator(f"{MESSAGES} li.warning")).to_contain_text("htmx_native_actions")
    expect(admin.page.locator(ROWS)).to_have_count(100)
    assert admin.kept


def test_a9_rendered_action_page_replaces_the_document(admin):
    """A9: an action returning a rendered page replaces the document, and its form completes the action."""
    admin.goto(SALES)
    page = admin.page
    picked = admin.run_action("confirm_page")
    page.get_by_text("Set 2 sales back to draft?").wait_for()
    with page.expect_navigation():
        page.click("input[value=Confirm]")
    expect(page.locator("ul.messagelist")).to_have_text("2 set back to draft.")
    assert Sales.objects.filter(pk__in=picked, status="draft").count() == 2


def test_opt_out_link_is_a_page_load(admin):
    """A link under ``data-admin-htmx="off"`` stays a normal page request."""
    admin.goto(SALES)
    page = admin.page
    page.evaluate("document.querySelector('#result_list thead').dataset.adminHtmx = 'off'")
    with page.expect_navigation():
        page.click("#result_list thead th.column-slug a")
    assert "o=1" in admin.query
    assert not admin.kept
