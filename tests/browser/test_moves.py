"""Page moves: a link to another admin page is fetched by the script and placed, or replaces the document."""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from tests.browser.conftest import MESSAGES
from tests.conftest import DELIVERIES, SALES
from tests.testapp.admin import site
from tests.testapp.models import Delivery, Sales

ROWS = "#result_list tbody tr"
ROW_LINK = "#result_list tbody tr a[href*='/change/']"
SIDEBAR_SALES = f"#nav-sidebar a[href='{SALES}']"


def requests_of(page):
    """The list that collects ``(resource type, path)`` of each document and XHR request of ``page``."""
    seen = []
    page.on(
        "request",
        lambda r: (
            seen.append((r.resource_type, urlsplit(r.url).path)) if r.resource_type in ("document", "xhr") else None
        ),
    )
    return seen


def link_to(page, href, **attributes):
    """Add a link to ``href`` at the top of the content region and return its selector."""
    page.evaluate(
        """([href, attributes]) => {
            const a = Object.assign(document.createElement("a"), { id: "go", href, textContent: "go" });
            Object.entries(attributes).forEach(([name, value]) => a.setAttribute(name, value));
            document.querySelector("#content-main").prepend(a);
        }""",
        [href, attributes],
    )
    return "#go"


def test_row_link_places_the_form_with_its_chrome_and_widgets(admin, data):
    """The form a row link shows has its body class, breadcrumbs, date shortcuts and inline rows, from one XHR."""
    admin.goto(SALES)
    page = admin.page
    seen = requests_of(page)
    admin.swap(lambda: page.locator(ROW_LINK).first.click())
    assert seen == [("xhr", urlsplit(page.url).path)]
    expect(page.locator("body")).to_have_class(re.compile(r"\bchange-form\b"))
    expect(page.locator("#container > nav .breadcrumbs")).to_contain_text("Sales")
    expect(page.locator("#container > nav")).to_have_count(1)
    expect(page.locator(".field-date .datetimeshortcuts")).to_have_count(1)
    items = page.locator("#items-group tbody tr.form-row:not(.empty-form)")
    before = items.count()
    expect(page.locator("#items-group .add-row a")).to_have_count(1)
    page.click("#items-group .add-row a")
    expect(items).to_have_count(before + 1)
    assert admin.kept


def test_sidebar_link_moves_to_another_admin(admin, data):
    """A sidebar link shows the other changelist: its sidebar row is current and its actions and native actions run."""
    admin.goto(DELIVERIES)
    page = admin.page
    admin.swap(lambda: page.click(SIDEBAR_SALES))
    expect(page.locator("h1")).to_have_text("Select sales to change")
    expect(page.locator("#nav-sidebar tr.current-model")).to_have_class(re.compile(r"\bmodel-sales\b"))
    expect(page.locator(ROWS)).to_have_count(100)
    page.fill("#nav-filter", "deliv")
    expect(page.locator("#nav-sidebar tr[class*='model-']:visible")).to_have_count(1)
    admin.swap(lambda: admin.run_action("mark_posted"))
    expect(page.locator(MESSAGES)).to_have_text("2 posted.")
    with page.expect_download() as download:
        admin.run_action("export_csv")
    assert download.value.suggested_filename == "sales.csv"
    assert admin.kept


def test_add_link_focuses_the_first_field(admin, data):
    """The add form a link shows starts at the top with the focus on its first field, as after a page load."""
    admin.goto(SALES)
    admin.swap(lambda: admin.page.click(".object-tools a.addlink"))
    expect(admin.page.locator("h1")).to_have_text("Add sales")
    expect(admin.page.locator("#id_slug")).to_be_focused()
    assert admin.page.evaluate("scrollY") == 0
    assert admin.kept


def test_delete_and_history_links_need_no_class(admin, data):
    """A Delete or History link without its class is a page move that the server answers with a dialog."""
    admin.goto(f"{SALES}{data[0].pk}/change/")
    page = admin.page
    page.evaluate("document.querySelectorAll('a.deletelink, a.historylink').forEach(a => { a.className = '' })")
    for name, heading in (("delete", "Delete"), ("history", f"Change history: {data[0]}")):
        admin.swap(lambda name=name: page.click(f"#content-start a[href$='/{name}/']"))
        expect(page.locator("#admin-htmx-dialog")).to_have_attribute("aria-label", heading)
        page.keyboard.press("Escape")
    assert page.url.endswith("/change/")
    assert admin.kept


def test_link_in_a_dialog_moves_the_page_and_closes_it(admin, data):
    """A link to another page inside the dialog shows that page and closes the dialog."""
    admin.goto(SALES)
    page = admin.page
    admin.swap(lambda: admin.run_action("delete_selected"))
    admin.swap(lambda: page.locator("#admin-htmx-dialog a[href*='/change/']").first.click())
    expect(page.locator("h1")).to_have_text("Change sales")
    expect(page.locator("#admin-htmx-dialog")).to_be_hidden()
    assert admin.kept


def test_file_behind_a_link_is_downloaded(admin, data):
    """A link under the admin that answers with a file downloads it and leaves the page as it is."""
    admin.goto(SALES)
    with admin.page.expect_download() as download:
        admin.page.click(link_to(admin.page, f"{SALES}export/"))
    assert download.value.suggested_filename == "sales.csv"
    assert admin.kept


@pytest.mark.parametrize(
    ("path", "shown"),
    [
        ("/admin/auth/group/", "Select group to change"),  # htmx_enabled = False
        ("/admin/testapp/tag/", "Select tag to change"),  # an admin without the mixin
        ("/admin/", "Site administration"),
        ("/admin/testapp/nope/", "Not Found"),
    ],
)
def test_page_that_cannot_be_placed_replaces_the_document(admin, data, path, shown):
    """A page without the script, or a 404, replaces the document from the one XHR; Back reloads the list."""
    admin.goto(SALES)
    page = admin.page
    seen = requests_of(page)
    page.click(link_to(page, path))
    expect(page.locator("h1").last).to_have_text(shown)
    assert page.url.endswith(path)
    assert seen == [("xhr", path)]
    assert not admin.kept
    page.go_back()
    expect(page).to_have_url(re.compile(re.escape(SALES) + "$"))
    expect(page.locator(ROWS)).to_have_count(100)


def test_login_redirect_replaces_the_document(admin, data):
    """A move after the session ended shows the login page at its address, with the wanted page as ``next``."""
    admin.goto(SALES)
    page = admin.page
    page.context.clear_cookies()
    page.locator(ROW_LINK).first.click()
    expect(page.locator("#login-form")).to_be_visible()
    assert re.search(r"/admin/login/\?next=/admin/testapp/sales/\d+/change/$", page.url)
    assert not admin.kept


def test_server_error_replaces_the_document(admin, data, monkeypatch):
    """A move the server answers with a 500 shows the error page and logs no htmx error."""
    errors = []
    admin.page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    admin.goto(DELIVERIES)
    monkeypatch.setattr(site.get_model_admin(Sales), "get_queryset", lambda request: 1 / 0)
    admin.page.click(SIDEBAR_SALES)
    expect(admin.page.get_by_text("Server Error (500)")).to_be_visible()
    assert admin.page.url.endswith(SALES)
    assert not admin.kept
    assert [text for text in errors if not text.startswith("Failed to load resource")] == []


def test_theme_without_a_page_region_loads_the_page(admin, data):
    """In a document without ``#content-start`` a link is left to the browser."""
    admin.goto(SALES)
    page = admin.page
    seen = requests_of(page)
    page.evaluate("document.querySelector('#content-start').removeAttribute('id')")
    with page.expect_navigation():
        page.locator(ROW_LINK).first.click()
    assert seen == [("document", urlsplit(page.url).path)]
    assert not admin.kept


def test_page_moves_off_loads_the_page(admin, data, monkeypatch):
    """With ``htmx_page_moves = False`` a link on that admin's pages is left to the browser."""
    monkeypatch.setattr(site.get_model_admin(Sales), "htmx_page_moves", False)
    admin.goto(SALES)
    page = admin.page
    seen = requests_of(page)
    with page.expect_navigation():
        page.locator(ROW_LINK).first.click()
    assert seen == [("document", urlsplit(page.url).path)]
    assert not admin.kept


def test_move_to_an_admin_with_page_moves_off_replaces_the_document(admin, data, monkeypatch):
    """A page of an admin with ``htmx_page_moves = False`` replaces the document when a move reaches it."""
    monkeypatch.setattr(site.get_model_admin(Sales), "htmx_page_moves", False)
    admin.goto(DELIVERIES)
    seen = requests_of(admin.page)
    admin.page.click(SIDEBAR_SALES)
    expect(admin.page.locator("h1")).to_have_text("Select sales to change")
    assert seen == [("xhr", SALES)]
    assert not admin.kept


def test_link_marked_off_loads_the_page(admin, data):
    """A link under ``data-admin-htmx="off"`` is left to the browser."""
    admin.goto(SALES)
    page = admin.page
    seen = requests_of(page)
    with page.expect_navigation():
        page.click(link_to(page, DELIVERIES, **{"data-admin-htmx": "off"}))
    assert seen == [("document", DELIVERIES)]
    assert not admin.kept


def test_back_and_forward_fetch_the_page_again(admin, data):
    """A row changed elsewhere shows its new value after Back, and again after Forward, each from one XHR."""
    sales = data[0]
    admin.goto(f"{SALES}?q={sales.slug}")
    page = admin.page
    admin.swap(lambda: page.locator(ROW_LINK).first.click())
    seen = requests_of(page)
    Sales.objects.filter(pk=sales.pk).update(value="111.11")
    admin.swap(page.go_back)
    expect(page.locator(f"{ROWS} td.field-value")).to_have_text("111.11")
    Sales.objects.filter(pk=sales.pk).update(value="222.22")
    admin.swap(page.go_forward)
    expect(page.locator("#id_value")).to_have_value("222.22")
    assert seen == [("xhr", SALES), ("xhr", f"{SALES}{sales.pk}/change/")]
    assert admin.kept


def test_back_restores_the_scroll_position(admin, data):
    """Back shows the list at the scroll position it was left at; Forward shows the form at its own."""
    admin.goto(SALES)
    page = admin.page
    page.evaluate("scrollTo(0, 600)")
    page.wait_for_function("scrollY === 600")
    in_view = f'[...document.querySelectorAll("{ROW_LINK}")].find(a => a.getBoundingClientRect().top > 0).click()'
    admin.swap(lambda: page.evaluate(in_view))
    expect(page.locator("h1")).to_have_text("Change sales")
    assert page.evaluate("scrollY") == 0
    page.evaluate("() => new Promise(done => { addEventListener('scroll', done, { once: true }); scrollTo(0, 150) })")
    admin.swap(page.go_back)
    expect(page.locator("h1")).to_have_text("Select sales to change")
    page.wait_for_function("scrollY === 600")
    admin.swap(page.go_forward)
    expect(page.locator("h1")).to_have_text("Change sales")
    page.wait_for_function("scrollY === 150")
    assert admin.kept


def test_move_places_the_page_at_once_under_smooth_scrolling(admin, data):
    """With ``scroll-behavior: smooth`` on the root, as some themes set it, a move and Back place the page at once."""
    admin.goto(SALES)
    page = admin.page
    page.evaluate("scrollTo(0, 600); document.documentElement.style.scrollBehavior = 'smooth'")
    in_view = f'[...document.querySelectorAll("{ROW_LINK}")].find(a => a.getBoundingClientRect().top > 0).click()'
    admin.swap(lambda: page.evaluate(in_view))
    expect(page.locator("h1")).to_have_text("Change sales")
    assert page.evaluate("scrollY") == 0
    admin.swap(page.go_back)
    expect(page.locator("h1")).to_have_text("Select sales to change")
    page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    assert page.evaluate("scrollY") == 600
    assert admin.kept


def test_move_to_an_anchor_lands_on_it(admin, data):
    """A link to an address with a fragment shows the page at the element the fragment names, as a page load does."""
    admin.page.set_viewport_size({"width": 1280, "height": 300})
    admin.goto(DELIVERIES)
    page = admin.page
    page.evaluate("document.documentElement.style.scrollBehavior = 'smooth'")
    admin.swap(lambda: page.click(link_to(page, f"{SALES}{data[0].pk}/change/#items-group")))
    expect(page.locator("h1")).to_have_text("Change sales")
    assert page.evaluate("Math.round(document.querySelector('#items-group').getBoundingClientRect().top)") == 0
    assert page.evaluate("location.hash") == "#items-group"
    assert admin.kept


def test_back_to_a_deleted_object_shows_where_the_server_sends_it(admin, data):
    """Back to the form of an object deleted elsewhere shows the page the server redirects to, in that entry."""
    sales = data[0]
    admin.goto(f"{SALES}?q={sales.slug}")
    page = admin.page
    admin.swap(lambda: page.locator(ROW_LINK).first.click())
    admin.swap(lambda: page.click(f"#nav-sidebar a[href='{DELIVERIES}']"))
    entries = page.evaluate("history.length")
    sales.delete()
    page.go_back()
    expect(page.locator("h1").last).to_have_text("Site administration")
    expect(page.locator("ul.messagelist")).to_contain_text("Perhaps it was deleted?")
    assert page.url.endswith("/admin/")
    assert page.evaluate("history.length") == entries
    page.go_back()
    expect(page).to_have_url(re.compile(re.escape(f"{SALES}?q={sales.slug}") + "$"))
    expect(page.locator("h1")).to_have_text("Select sales to change")


@pytest.mark.parametrize("theme_jquery", [False, True])
def test_script_a_move_loads_gets_the_admin_jquery(admin, data, theme_jquery):
    """select2 loaded for a moved-to form attaches to ``django.jQuery``; a theme's global jQuery stays as it was."""
    errors = []
    admin.goto(SALES)
    page = admin.page
    page.on("console", lambda message: errors.append(message.text) if message.type in ("error", "warning") else None)
    page.on("pageerror", lambda error: errors.append(str(error)))
    assert page.evaluate("typeof django.jQuery.fn.select2") == "undefined"
    if theme_jquery:
        page.evaluate("window.jQuery = window.$ = Object.assign(() => {}, { theme: true, fn: {} })")
    admin.swap(lambda: page.click(link_to(page, f"{DELIVERIES}{Delivery.objects.first().pk}/change/")))
    expect(page.locator(".field-sales .select2-container")).to_have_count(1)
    assert (
        page.evaluate("[window.jQuery && window.jQuery.theme, window.$ && window.$.theme]")
        == [theme_jquery or None] * 2
    )
    assert errors == []
    assert admin.kept


def test_widget_that_fails_leaves_the_others_their_turn(admin, data):
    """A widget initialiser that throws after a move is logged, and the inline rows and date shortcuts still work."""
    admin.goto(DELIVERIES)
    page = admin.page
    page.evaluate("() => { django.jQuery.fn.djangoAdminSelect2 = () => { throw new Error('no select2') } }")
    admin.swap(lambda: page.click(link_to(page, f"{SALES}{data[0].pk}/change/")))
    expect(page.locator("#items-group .add-row a")).to_have_count(1)
    expect(page.locator(".field-date .datetimeshortcuts")).to_have_count(1)
    assert admin.kept
