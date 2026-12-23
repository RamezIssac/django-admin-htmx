"""Live validation in the browser: a changed field of the add or change form shows or clears its own error."""

from urllib.parse import parse_qs

import pytest
from django.contrib.auth.models import Group, User
from playwright.sync_api import expect

from tests.conftest import LIVE, SALES
from tests.testapp.models import Delivery

DATE_ERROR = "Enter a valid date."
REQUIRED = "This field is required."
UNLOAD = "Permissions policy violation: unload"  # Chromium on the unload listener of Django 5.2's admin scripts
QUANTITY_ERROR = "Ensure this value is greater than or equal to 0."


def checks_of(page):
    """The list that collects the POST data, as ``{name: [values]}``, of each live validation request of ``page``."""
    seen = []
    page.on(
        "request",
        lambda r: (
            seen.append(parse_qs(r.post_data, keep_blank_values=True)) if "_validate=" in (r.post_data or "") else 0
        ),
    )
    return seen


def checked(name):
    """A predicate for the response to a check that names the field ``name``."""
    return lambda response: name in parse_qs(response.request.post_data or "").get("_validate", [])


def change(page, selector, value):
    """Type ``value`` into the field and leave it; the answer of the check it starts has arrived on return."""
    page.fill(selector, value)
    with page.expect_response(checked(page.get_attribute(selector, "name"))):
        page.locator(selector).blur()


def reveal(page, selector):
    """Open the tab that holds the element, on a theme that spreads a form over tabs."""
    tab = "el => el.closest('.tab-pane') && document.querySelector(`[data-bs-target='#${el.closest('.tab-pane').id}']`)"
    button = page.locator(selector).evaluate_handle(tab).as_element()
    if button:
        button.click()


def until(page, condition):
    """Wait, two seconds at most, until ``condition()`` holds."""
    for _ in range(40):
        if condition():
            return
        page.wait_for_timeout(50)
    raise AssertionError("the condition did not hold within two seconds")


@pytest.fixture
def console(admin):
    """The console errors of the page; each test that takes it ends with none besides Django 5.2's own."""
    errors = []
    admin.page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    yield errors
    assert [error for error in errors if UNLOAD not in error] == []


def test_a29_bad_date_shows_its_error_and_the_corrected_date_clears_it(theme, admin, data, console):
    """A29, F21: the error of the changed field appears and clears; no other error, no note, no scroll, no save."""
    sales = data[0]
    admin.page.set_viewport_size({"width": 1280, "height": 500})
    admin.goto(f"{LIVE}{sales.pk}/change/")
    page = admin.page
    checks = checks_of(page)
    page.evaluate("addEventListener('admin-htmx:errors-placed', () => { window.__placed = true })")
    change(page, "#id_slug", "bad")  # a second invalid value, which the check of the date leaves alone
    page.locator("#id_date").scroll_into_view_if_needed()
    top = page.evaluate("scrollY")
    change(page, "#id_date", "no")
    expect(page.locator("#errors-date")).to_have_text(DATE_ERROR)
    expect(page.locator("#content-main ul.errorlist")).to_have_count(1)
    expect(page.locator(".errornote")).to_have_count(0)
    assert page.evaluate("[scrollY, window.__placed]") == [top, None]
    change(page, "#id_date", "2025-02-03")
    expect(page.locator("#errors-date")).to_be_empty()
    expect(page.locator("#content-main .errors")).to_have_count(0)
    assert [check["_validate"] for check in checks] == [["slug"], ["date"], ["date"]]
    assert admin.kept
    sales.refresh_from_db()
    assert (sales.slug, str(sales.date)) == ("S-001", "2024-01-04")


def test_date_set_by_the_calendar_shortcut_is_checked_when_the_field_is_left(theme, admin, data, console):
    """The stock Today link fills the date without a change event: leaving the field checks it."""
    admin.goto(f"{LIVE}{data[0].pk}/change/")
    page = admin.page
    checks = checks_of(page)
    change(page, "#id_date", "no")
    expect(page.locator("#errors-date")).to_have_text(DATE_ERROR)
    page.click(".field-date .datetimeshortcuts a >> nth=0")
    with page.expect_response(checked("date")):
        page.locator("#id_date").blur()
    expect(page.locator("#errors-date")).to_be_empty()
    page.locator("#id_date").focus()
    page.locator("#id_date").blur()  # left as it is: no check
    page.wait_for_timeout(200)
    assert [check["_validate"] for check in checks] == [["date"], ["date"]]


def test_form_placed_by_a_move_validates_as_one_loaded(theme, admin, data, console):
    """A change form reached by a page move checks its fields; the changelist it came from starts no check."""
    admin.goto(LIVE)
    page = admin.page
    admin.swap(lambda: page.locator("#result_list tbody tr a[href*='/change/']").first.click())
    change(page, "#id_date", "no")
    expect(page.locator("#errors-date")).to_have_text(DATE_ERROR)
    assert admin.kept


def test_error_of_the_last_save_clears_when_the_field_becomes_valid(theme, admin, data, console):
    """Errors a Save placed clear field by field as each becomes valid; the note goes with the last one."""
    admin.goto(f"{LIVE}{data[0].pk}/change/")
    page = admin.page
    change(page, "#id_date", "no")
    change(page, "#id_slug", "")
    expect(page.locator(".errornote")).to_have_count(0)
    page.click("[name=_save]")
    expect(page.locator("#errors-__note__ .errornote")).to_have_count(1)
    expect(page.locator("#errors-date")).to_have_text(DATE_ERROR)
    expect(page.locator("#errors-slug")).to_have_text(REQUIRED)
    change(page, "#id_date", "2025-02-03")
    expect(page.locator("#errors-date")).to_be_empty()
    expect(page.locator("#errors-slug")).to_have_text(REQUIRED)
    expect(page.locator("#errors-__note__ .errornote")).to_have_count(1)
    change(page, "#id_slug", "S-001")
    expect(page.locator("#errors-slug")).to_be_empty()
    expect(page.locator(".errornote")).to_have_count(0)
    expect(page.locator("#content-main .errors")).to_have_count(0)
    assert admin.kept


@pytest.mark.parametrize("theme", ["stock"], indirect=True)
def test_errors_a_page_load_printed_clear_too(theme, admin, data, console):
    """The stock markup of an error a page load printed goes when a check finds its field valid."""
    admin.goto(f"{LIVE}{data[0].pk}/change/")
    page = admin.page
    page.evaluate("document.querySelector('#sales_form').dataset.adminHtmx = 'off'")
    page.fill("#id_date", "no")
    with page.expect_navigation():
        page.click("[name=_save]")
    expect(page.locator(".field-date ul.errorlist")).to_have_text(DATE_ERROR)
    expect(page.locator("p.errornote")).to_have_count(1)
    change(page, "#id_date", "2025-02-03")
    expect(page.locator("#content-main ul.errorlist")).to_have_count(0)
    expect(page.locator("#content-main .errors")).to_have_count(0)
    expect(page.locator("p.errornote")).to_have_count(0)


def test_inline_row_field_and_an_added_row(theme, admin, data, console):
    """A field of an inline row shows its error in its row; a row added and left empty shows none."""
    admin.goto(f"{LIVE}{data[0].pk}/change/")
    page = admin.page
    reveal(page, "#id_items-0-quantity")
    change(page, "#id_items-0-quantity", "-5")
    expect(page.locator("#errors-items-0-quantity")).to_have_text(QUANTITY_ERROR)
    page.locator("#items-group .add-row a").click()
    change(page, "#id_items-3-quantity", "-1")
    expect(page.locator("#errors-items-3-quantity")).to_have_text(QUANTITY_ERROR)
    expect(page.locator("#content-main ul.errorlist")).to_have_count(2)
    change(page, "#id_items-3-quantity", "1")  # the row is back at its defaults: its empty product is no error
    expect(page.locator("#errors-items-3-quantity")).to_be_empty()
    change(page, "#id_items-0-quantity", "5")
    expect(page.locator("#errors-items-0-quantity")).to_be_empty()
    assert data[0].items.count() == 3


def test_newer_check_waits_for_the_older_one_and_carries_its_fields(theme, admin, data, console):
    """Two quick changes: the second check waits for the first answer, names both fields and has the last word."""
    admin.goto(f"{LIVE}{data[0].pk}/change/")
    page = admin.page
    checks = checks_of(page)
    held = []

    def hold_the_first(route):
        """Keep the first check unanswered; let every other request through."""
        if held or "_validate=" not in (route.request.post_data or ""):
            route.continue_()
        else:
            held.append(route)

    page.route("**/change/", hold_the_first)
    page.fill("#id_date", "no")
    page.locator("#id_date").blur()
    until(page, lambda: len(held) == 1)
    page.fill("#id_date", "2025-02-03")
    page.fill("#id_slug", "")
    page.locator("#id_slug").blur()
    page.wait_for_timeout(200)
    assert [check["_validate"] for check in checks] == [["date"]]
    with page.expect_response(checked("slug")):
        held[0].continue_()
    expect(page.locator("#errors-slug")).to_have_text(REQUIRED)
    expect(page.locator("#errors-date")).to_be_empty()
    assert [check["_validate"] for check in checks] == [["date"], ["date", "slug"]]
    change(page, "#id_slug", "S-555")
    assert checks[-1]["_validate"] == ["slug"]


def test_no_check_starts_while_a_save_runs_and_a_save_overtakes_a_check(theme, admin, data, console):
    """A29: a change during a Save sends nothing; the answer of a check sent before the Save is dropped."""
    admin.goto(f"{LIVE}{data[0].pk}/change/")
    page = admin.page
    checks = checks_of(page)
    held = {}

    def hold_one_of_each(route):
        """Keep the first check and the first save unanswered."""
        kind = "check" if "_validate=" in (route.request.post_data or "") else "save"
        if kind in held:
            route.continue_()
        else:
            held[kind] = route

    page.route("**/change/", hold_one_of_each)
    page.fill("#id_date", "no")
    page.locator("#id_date").blur()
    until(page, lambda: sorted(held) == ["check"])
    page.click("[name=_save]")
    until(page, lambda: sorted(held) == ["check", "save"])
    page.fill("#id_slug", "")
    page.locator("#id_slug").blur()
    page.wait_for_timeout(200)
    assert [check["_validate"] for check in checks] == [["date"]]
    held["save"].continue_()
    expect(page.locator("#errors-date")).to_have_text(DATE_ERROR)
    late = '<div id="errors-date" data-anchor="id_date" hx-swap-oob="innerHTML"><ul class="errorlist"><li>late</li></ul></div>'
    held["check"].fulfill(
        body=late, headers={"X-Admin-Htmx": "errors", "HX-Reswap": "none", "Content-Type": "text/html"}
    )
    page.wait_for_timeout(200)
    expect(page.locator("#errors-date")).to_have_text(DATE_ERROR)
    assert admin.kept


def test_a29_files_and_passwords_stay_in_the_browser(theme, admin, data, tmp_path, console):
    """A29: a check sends no file and no password value, and a file or password field starts none."""
    page = admin.page
    checks = checks_of(page)
    admin.goto("/live/auth/user/add/")
    page.fill("#id_password1", "a secret value")
    page.fill("#id_password2", "a secret value")
    change(page, "#id_username", "admin")
    expect(page.locator("#errors-username")).to_have_text("A user with that username already exists.")
    assert len(checks) == 1 and not {"password1", "password2"} & set(checks[0])
    assert "a secret value" not in str(checks)

    admin.goto(f"{LIVE}{data[0].pk}/change/")
    attachment = tmp_path / "terms.txt"
    attachment.write_text("terms")
    page.set_input_files("#id_attachment", attachment)
    change(page, "#id_date", "no")
    assert len(checks) == 2 and "attachment" not in checks[1]
    assert page.eval_on_selector("#id_attachment", "input => input.files.length") == 1


def test_password_page_starts_no_check(theme, admin, console):
    """D17: on the user password page of an admin with live validation, no field starts a check."""
    user = User.objects.create_user("target", password="old-password-1")
    page = admin.page
    checks = checks_of(page)
    admin.goto(f"/live/auth/user/{user.pk}/password/")
    assert page.locator("script[data-live-validation=on]").count() == 1
    for field in ("#id_password1", "#id_password2"):
        page.fill(field, "Typed-Secret-417")
        page.locator(field).blur()
    choice = page.locator("#id_usable_password input[value=false]")  # django-jazzy-tabler 0.4.2 prints no choice
    if theme == "stock":
        choice.check()
    page.wait_for_timeout(300)
    assert checks == []
    user.refresh_from_db()
    assert user.check_password("old-password-1")


def test_filter_horizontal_sends_every_chosen_option(theme, admin, console):
    """A check carries all options of a filter_horizontal chosen box, selected or not, as a submit does."""
    groups = Group.objects.bulk_create(Group(name=name) for name in ("buyers", "sellers", "auditors"))
    user = User.objects.create_user("carol", password="pw")
    admin.goto(f"/live/auth/user/{user.pk}/change/")
    page = admin.page
    checks = checks_of(page)
    reveal(page, "#id_groups_from")
    page.select_option("#id_groups_from", [str(groups[0].pk), str(groups[2].pk)])
    page.click("#id_groups_add")
    reveal(page, "#id_first_name")
    change(page, "#id_first_name", "Carol")
    assert sorted(checks[-1]["groups"]) == sorted([str(groups[0].pk), str(groups[2].pk)])
    reveal(page, "#id_date_joined_0")
    change(page, "#id_date_joined_0", "no")
    expect(page.locator("#errors-date_joined")).to_have_text(DATE_ERROR)
    expect(page.locator("#errors-date_joined")).to_be_visible()
    assert not user.groups.exists()


def test_select2_choice_is_checked(theme, admin, data, console):
    """A choice made in a select2 box, which reports it through jQuery only, starts a check."""
    delivery = Delivery.objects.first()
    admin.goto(f"/live/testapp/delivery/{delivery.pk}/change/")
    page = admin.page
    checks = checks_of(page)
    page.click(".field-sales .select2-selection")
    page.fill(".select2-search__field", "S-002")
    with page.expect_response(checked("sales")):
        page.click(".select2-results__option:has-text('S-002')")
    assert [check["_validate"] for check in checks] == [["sales"]]
    assert checks[0]["sales"] == [str(data[1].pk)]


def test_choice_in_a_select_is_checked(theme, admin, data, console):
    """A select starts a check: natively on the stock theme, through the theme's select2 on jazzy-tabler."""
    admin.goto(f"{LIVE}{data[0].pk}/change/")
    page = admin.page
    checks = checks_of(page)
    box = page.locator(".field-status .select2-selection")
    with page.expect_response(checked("status")):
        if box.count():
            box.click()
            page.click(".select2-results__option:has-text('Posted')")
        else:
            page.select_option("#id_status", "posted")
    assert [(check["_validate"], check["status"]) for check in checks] == [(["status"], ["posted"])]


def test_no_check_without_the_switch_or_outside_the_form(theme, admin, data, console):
    """An admin without the switch, a changelist with editable rows and a field opted out send no check."""
    page = admin.page
    checks = checks_of(page)
    admin.goto(f"{SALES}{data[0].pk}/change/")
    page.fill("#id_date", "no")
    page.locator("#id_date").blur()
    admin.goto("/live/testapp/delivery/")
    page.fill("#id_form-0-due", "no")
    page.locator("#id_form-0-due").blur()
    admin.goto(f"{LIVE}{data[0].pk}/change/")
    page.evaluate("document.querySelector('#id_date').dataset.adminHtmx = 'off'")
    page.fill("#id_date", "no")
    page.locator("#id_date").blur()
    page.wait_for_timeout(200)
    assert checks == []
    expect(page.locator("#content-main ul.errorlist")).to_have_count(0)
