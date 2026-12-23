"""Preload (S19): the request of a click starts at the press, or after a rest of the pointer, and the click takes it."""

import re
import time
from urllib.parse import urlsplit

import pytest
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from playwright.sync_api import expect

from tests.browser.conftest import MESSAGES, Browser
from tests.conftest import CLIENTS, DELIVERIES, LIVE, SALES
from tests.testapp.admin import live_site, site
from tests.testapp.models import Client, Delivery, Sales

ROW_LINK = "#result_list tbody tr a[href*='/change/']"
SORT = "#result_list thead a[href='?o=5']"
ROW = "#result_list tbody tr:nth-child({}) a[href*='/change/']"
AWAY = (3, 400)  # a point of the page with no link under it: the left edge
LOOK = "[location.href, history.length, document.title, document.documentElement.outerHTML]"


def xhrs(page):
    """The list that collects ``(path, preloaded)`` of each XHR of ``page``."""
    seen = []
    page.on(
        "request",
        lambda r: (
            seen.append((urlsplit(r.url).path, "hx-preloaded" in r.headers)) if r.resource_type == "xhr" else None
        ),
    )
    return seen


def pinned(page, href, name="pin", **attributes):
    """Add a link to ``href`` that stays through every swap (fixed, outside the page region) and return its selector."""
    page.evaluate(
        """([href, id, attributes]) => {
            const a = Object.assign(document.createElement("a"), { id, href, textContent: id });
            const top = 40 + 10 * document.querySelectorAll("body > a").length;
            a.style.cssText = `position: fixed; top: ${top}%; right: 0; z-index: 9999; padding: 1em; background: #ff0`;
            Object.entries(attributes).forEach(([name, value]) => a.setAttribute(name, value));
            document.body.append(a);
        }""",
        [href, name, attributes],
    )
    return f"#{name}"


def point_at(page, selector):
    """Move the pointer to the middle of the first element that matches ``selector``."""
    target = page.locator(selector).first
    target.scroll_into_view_if_needed()
    box = target.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)


def preloaded(page, selector, press=True):
    """Rest on the link, press it when asked, and wait for the answer of the preload this starts."""
    with page.expect_response(lambda response: "hx-preloaded" in response.request.headers) as answer:
        point_at(page, selector)
        if press:
            page.mouse.down()
    answer.value.finished()
    return answer.value


def let_go(page):
    """Take the pointer off the link and release the button there: no click reaches the link."""
    page.mouse.move(*AWAY)
    page.mouse.up()


def quiet(page, seen):
    """Wait longer than a rest and a request take, then tell that no XHR left the page."""
    page.wait_for_timeout(300)
    return seen == []


@pytest.fixture
def hover(monkeypatch):
    """Every admin of both sites preloads after a rest of the pointer."""
    for admin_site in (site, live_site):
        for model_admin in admin_site._registry.values():
            monkeypatch.setattr(model_admin, "htmx_preload", "hover", raising=False)


@pytest.mark.parametrize(
    ("start", "link", "shown"),
    [
        (SALES, ROW_LINK, "#sales_form"),  # a page move
        (SALES, SORT, "#result_list thead a[href*='o=-5']"),  # a changelist control: the sorted column sorts back
        (f"{CLIENTS}1/change/", "a.deletelink", "#admin-htmx-dialog[open]"),  # a dialog
    ],
)
def test_press_starts_the_request_and_the_click_takes_it(admin, data, start, link, shown):
    """The press sends the GET and changes nothing; the release shows the answer, and no second request leaves."""
    client = Client.objects.create(name="Lone")
    admin.goto(start.replace("/1/", f"/{client.pk}/"))
    page = admin.page
    seen = xhrs(page)
    before = page.evaluate(LOOK)
    answer = preloaded(page, link)
    assert page.evaluate(LOOK) == before
    admin.swap(page.mouse.up)
    expect(page.locator(shown).first).to_be_visible()
    assert seen == [(urlsplit(answer.url).path, True)]
    assert admin.kept


def test_redirect_is_followed_from_the_answer_of_the_preload(admin, data):
    """A link answered with ``HX-Redirect`` costs the two requests of the redirect, the first one preloaded."""
    admin.goto(DELIVERIES)
    seen = xhrs(admin.page)
    admin.swap(lambda: admin.page.click(pinned(admin.page, f"{SALES}latest/")))
    expect(admin.page.locator("#result_list")).to_be_visible()
    assert admin.query == "?o=-2"
    assert seen == [(f"{SALES}latest/", True), (SALES, False)]
    assert admin.kept


@pytest.mark.parametrize("press", [True, False])
def test_gesture_without_a_click_changes_nothing(admin, data, hover, press):
    """A press or a rest that no click follows leaves the page, the history and a message that waits as they were."""
    gone = Sales.objects.create(slug="S-gone", date="2025-01-01", client=data[0].client, value=1)
    admin.goto(SALES)
    page = admin.page
    seen = xhrs(page)
    go = pinned(page, f"{SALES}{gone.pk}/change/")
    before = page.evaluate(LOOK)
    assert preloaded(page, ROW.format(2), press).status == 200
    let_go(page)
    assert page.evaluate(LOOK) == before
    gone.delete()
    assert page.request.get(f"{SALES}remind/").status == 204
    assert preloaded(page, go, press).status == 204  # the message of the deleted object is not stored
    let_go(page)
    assert preloaded(page, ROW.format(3), press).status == 204  # the reminder is not consumed
    let_go(page)
    assert page.evaluate(LOOK) == before
    assert [preload for path, preload in seen] == [True, True, True]
    page.locator(ROW.format(2)).focus()
    admin.swap(lambda: page.keyboard.press("Enter"))  # a move by keyboard: its page shows the message
    expect(page.locator(MESSAGES)).to_have_text("Reminder.")


def test_enter_on_a_link_sends_one_request_without_preload(admin, data):
    """Enter on a focused link moves as before: one XHR, which is no preload."""
    admin.goto(SALES)
    page = admin.page
    seen = xhrs(page)
    page.locator(ROW_LINK).first.focus()
    admin.swap(lambda: page.keyboard.press("Enter"))
    expect(page.locator("#sales_form")).to_be_visible()
    assert seen == [(urlsplit(page.url).path, False)]
    assert admin.kept


def test_rest_preloads_and_a_pass_does_not(admin, data, hover):
    """In hover mode a pointer that crosses a link sends nothing; one that rests sends the GET the click then takes."""
    admin.goto(SALES)
    page = admin.page
    seen = xhrs(page)
    point_at(page, ROW_LINK)
    page.mouse.move(*AWAY)
    assert quiet(page, seen)
    answer = preloaded(page, ROW_LINK, press=False)
    admin.swap(lambda: page.locator(ROW_LINK).first.click())
    expect(page.locator("#sales_form")).to_be_visible()
    assert seen == [(urlsplit(answer.url).path, True)]
    assert admin.kept


def test_leaving_the_link_before_the_answer_ends_the_request(admin, data, hover):
    """A rest whose answer has not come when the pointer leaves is aborted; the click later sends its own request."""
    admin.goto(SALES)
    page = admin.page
    seen = xhrs(page)
    waiting, failed = [], []
    page.route(re.compile(r"/change/$"), lambda route: waiting.append(route))  # the request stays in flight
    page.on("requestfailed", lambda request: failed.append(request.failure))
    point_at(page, ROW_LINK)
    page.wait_for_timeout(300)
    assert len(waiting) == 1
    page.mouse.move(*AWAY)
    page.wait_for_timeout(100)
    assert failed == ["net::ERR_ABORTED"]
    page.unroute(re.compile(r"/change/$"))
    admin.swap(lambda: page.locator(ROW_LINK).first.click())
    expect(page.locator("#sales_form")).to_be_visible()
    assert [preload for path, preload in seen] == [True, True]


def test_data_saver_keeps_a_rest_from_preloading(admin, data, hover):
    """With the browser's data saver on a rest sends nothing; the press still does."""
    admin.page.add_init_script("Object.defineProperty(navigator, 'connection', { value: { saveData: true } })")
    admin.goto(SALES)
    page = admin.page
    seen = xhrs(page)
    point_at(page, ROW_LINK)
    assert quiet(page, seen)
    preloaded(page, ROW_LINK)
    assert len(seen) == 1


def posts(response):
    """Whether ``response`` answers a POST."""
    return response.request.method == "POST"


def checks(response):
    """Whether ``response`` answers a live validation request."""
    return posts(response) and "_validate" in response.request.post_data


def to_the_form(admin, sales):
    """Open the live form of ``sales`` from its list, which leaves the list one step back."""
    admin.goto(f"{LIVE}?q={sales.slug}")
    admin.swap(lambda: admin.page.locator(ROW_LINK).first.click())


def check(admin, field="#id_value", value="12"):
    """Change a field: a live validation request, answered before the test goes on."""
    with admin.page.expect_response(checks):
        admin.page.fill(field, value)
        admin.page.locator(field).blur()


def invalid_save(admin):
    """Save the form with a bad date, after the check of that date: an errors answer, and the page stays."""
    check(admin, "#id_date", "no")
    with admin.page.expect_response(lambda response: posts(response) and not checks(response)):
        admin.page.click("[name=_save]")


# what happens between the press and the click, the page it happens on, and the XHRs for the pinned link's page
BETWEEN = {
    "5 seconds": (to_the_form, lambda admin: admin.page.wait_for_timeout(5_100), 2),
    "a save": (to_the_form, invalid_save, 2),
    "an action": (
        lambda admin, sales: admin.goto(LIVE),
        lambda admin: admin.swap(lambda: admin.run_action("mark_posted")),
        2,
    ),
    "a move": (to_the_form, lambda admin: admin.swap(lambda: admin.page.click(pinned(admin.page, LIVE, "other"))), 2),
    "Back": (to_the_form, lambda admin: admin.swap(admin.page.go_back), 2),
    "a live validation": (to_the_form, check, 1),
    "nothing": (to_the_form, lambda admin: None, 1),
}


@pytest.mark.parametrize("between", BETWEEN)
def test_held_answer_is_dropped_by_time_and_by_other_requests(admin, data, between):
    """An answer held for a click is dropped after 5 seconds, by a save, an action, a move and Back; not by a check."""
    start, happen, requests = BETWEEN[between]
    start(admin, data[0])
    page = admin.page
    clients = "/live/testapp/client/"
    go = pinned(page, clients)
    seen = xhrs(page)
    preloaded(page, go)
    let_go(page)
    happen(admin)
    Client.objects.filter(pk=data[0].client.pk).update(name="Renamed since")
    admin.swap(lambda: page.click(go))
    expect(page).to_have_url(re.compile(f"{clients}$"))
    assert seen.count((clients, True)) == requests
    assert (page.locator("#result_list").get_by_text("Renamed since").count() == 1) is (requests == 2)
    assert admin.kept


def link_with(**attributes):
    """A case of a pinned link to the deliveries list with ``attributes``."""
    return (SALES, DELIVERIES, attributes)


# the page, and the pinned link's address and attributes
LEFT_ALONE = {
    "marked off": link_with(**{"data-admin-htmx": "off"}),
    "a target": link_with(target="_blank"),
    "a download": link_with(download=""),
    "another site": (SALES, "https://example.com/admin/", {}),
    "outside the admin": (SALES, "/live/testapp/sales/", {}),
    "logout": (SALES, "/admin/logout/", {}),
    "a popup": (SALES, f"{DELIVERIES}?_popup=1", {}),
    "a page without the script": ("/admin/auth/group/", DELIVERIES, {}),  # htmx_enabled = False
    "a popup window": (f"{SALES}?_popup=1", DELIVERIES, {}),
}


@pytest.mark.parametrize("case", LEFT_ALONE)
def test_no_preload_for_a_link_the_click_leaves_to_the_browser(admin, data, hover, case):
    """Neither a rest nor a press sends a request for a link whose click is not the script's, nor for logout."""
    start, href, attributes = LEFT_ALONE[case]
    admin.goto(start)
    page = admin.page
    go = pinned(page, href, **attributes)
    seen = xhrs(page)
    point_at(page, go)
    assert quiet(page, seen)
    page.mouse.down()
    assert quiet(page, seen)


@pytest.mark.parametrize("button", ["left", "right"])
def test_no_preload_with_a_modifier_key_or_another_button(admin, data, button):
    """A press with Control held, or with another button, is the browser's: no request."""
    admin.goto(SALES)
    page = admin.page
    seen = xhrs(page)
    point_at(page, ROW_LINK)
    if button == "left":
        page.keyboard.down("Control")
    page.mouse.down(button=button)
    assert quiet(page, seen)


@pytest.mark.parametrize("switch", ["htmx_preload", "htmx_page_moves", "no page region"])
def test_no_preload_when_switched_off_or_without_the_page_region(admin, data, monkeypatch, switch):
    """``htmx_preload = "off"``, ``htmx_page_moves = False`` and a theme without ``#content-start``: no preload."""
    if switch != "no page region":
        monkeypatch.setattr(site.get_model_admin(Sales), switch, "off" if switch == "htmx_preload" else False)
    admin.goto(SALES)
    page = admin.page
    if switch == "no page region":
        page.evaluate("document.querySelector('#content-start').removeAttribute('id')")
    seen = xhrs(page)
    for link in (ROW_LINK, SORT):
        point_at(page, link)
        page.mouse.down()
        assert quiet(page, seen)
        let_go(page)


def test_no_preload_starts_while_another_request_runs(admin, data):
    """A press while a move is on its way starts no preload, and its click replaces the move with its own request."""
    admin.goto(SALES)
    page = admin.page
    go = pinned(page, CLIENTS)
    slow = pinned(page, DELIVERIES, "slow")
    travelling = []
    page.route(re.compile(f"{DELIVERIES}$"), lambda route: travelling.append(route))
    seen = xhrs(page)
    page.click(slow)
    page.wait_for_function("document.querySelector('.htmx-request')")
    point_at(page, go)
    page.mouse.down()
    assert not quiet(page, seen) and seen == [(DELIVERIES, True)]
    admin.swap(page.mouse.up)
    expect(page).to_have_url(re.compile(f"{CLIENTS}$"))
    assert seen == [(DELIVERIES, True), (CLIENTS, False)]
    page.unroute_all(behavior="ignoreErrors")


def look_after(admin, go, away=True):
    """Click the pinned link and return what the page then shows: address, title, text, and its history step."""
    page = admin.page
    entries = page.evaluate("history.length")
    page.click(go)
    page.wait_for_function(f"document.documentElement.dataset.marker !== 'kept' || {str(not away).lower()}")
    page.wait_for_load_state()
    shown = page.evaluate("[location.pathname + location.search, document.title, document.body.innerText]")
    return [*shown, page.evaluate("history.length") - entries]


@pytest.mark.parametrize("fault", ["login", "403", "404", "500", "deleted"])
def test_answer_looks_the_same_with_and_without_preload(admin, data, monkeypatch, fault):
    """A login redirect, a 403, a 404, a 500 and a deleted object show the same page for off, press and hover."""
    sales = site.get_model_admin(Sales)
    target = {"404": "/admin/testapp/nope/", "deleted": f"{SALES}{data[0].pk}/change/"}.get(fault, SALES)
    looks = {}
    for mode in ("off", "press", "hover"):
        with monkeypatch.context() as patch:
            patch.setattr(site.get_model_admin(Delivery), "htmx_preload", mode)
            admin.goto(DELIVERIES)
            page = admin.page
            go = pinned(page, target)
            cookies = page.context.cookies()
            if fault == "login":
                page.context.clear_cookies()
            elif fault == "403":
                patch.setattr(sales, "has_view_or_change_permission", lambda request, obj=None: False)
            elif fault == "500":
                patch.setattr(sales, "get_queryset", lambda request: 1 / 0)
            elif fault == "deleted":
                Sales.objects.filter(pk=data[0].pk).delete()
            seen = xhrs(page)
            if mode == "hover":
                preloaded(page, go, press=False)
            looks[mode] = look_after(admin, go)
            assert seen[0] == (target, mode != "off")
            # a redirect is a second request; the preload of a deleted object gets a 204 first
            assert len(seen) == {"login": 2, "deleted": 2 + (mode != "off")}.get(fault, 1)
            assert not admin.kept
            page.context.add_cookies(cookies)
    assert looks["press"] == looks["off"] == looks["hover"]
    assert looks["off"][0] != DELIVERIES


def test_busy_look_starts_at_the_click(admin, data, monkeypatch):
    """The page is not dimmed between the press and the release, and dimmed from the click to the answer."""
    sales = site.get_model_admin(Sales)
    stock = sales.get_queryset
    monkeypatch.setattr(sales, "get_queryset", lambda request: time.sleep(0.6) or stock(request))
    dimmed = "document.body.matches('.htmx-request') && getComputedStyle(document.querySelector('#content-start'))"
    dimmed += ".opacity < 1"
    for mode in ("off", "press"):
        monkeypatch.setattr(site.get_model_admin(Delivery), "htmx_preload", mode)
        admin.goto(DELIVERIES)
        page = admin.page
        go = pinned(page, SALES)
        seen = xhrs(page)
        point_at(page, go)
        page.mouse.down()
        page.wait_for_timeout(150)
        assert len(seen) == (mode == "press")
        assert page.evaluate("document.querySelector('.htmx-request')") is None
        admin.swap(lambda page=page: (page.mouse.up(), page.wait_for_function(dimmed)))
        expect(page).to_have_url(re.compile(f"{SALES}$"))
        assert page.evaluate("document.querySelector('.htmx-request')") is None
        assert len(seen) == 1


@pytest.mark.parametrize("taken", ["the session", "the permission"])
def test_server_has_the_word_when_access_ends_between_press_and_click(admin, data, taken):
    """A session that ends or a permission taken away after the press shows what the server answers: login, or 403."""
    admin.goto(SALES)
    page = admin.page
    travelling = []
    page.route(re.compile(r"/change/$"), lambda route: travelling.append(route))
    seen = xhrs(page)
    point_at(page, ROW_LINK)
    page.mouse.down()
    page.wait_for_timeout(200)
    if taken == "the session":
        Session.objects.all().delete()
    else:
        User.objects.update(is_superuser=False)
    with page.expect_response(lambda response: "hx-preloaded" in response.request.headers) as answer:
        travelling[0].continue_()
    answer.value.finished()
    page.mouse.up()
    if taken == "the session":
        expect(page.locator("#id_username")).to_be_visible()
        assert re.search(r"/admin/login/\?next=/admin/testapp/sales/\d+/change/$", page.url)
    else:
        expect(page.get_by_text("403 Forbidden")).to_be_visible()
        assert page.url.endswith("/change/")
    assert seen[0][1] and len(seen) == 1 + (taken == "the session")  # the redirect to the login page
    assert not admin.kept


@pytest.fixture
def phone(browser, playwright, base_url, admin_client, data):
    """A page of an emulated phone (Pixel 7: touch, no mouse), logged in as a superuser."""
    context = browser.new_context(base_url=base_url, **playwright.devices["Pixel 7"])
    cookie = admin_client.cookies[settings.SESSION_COOKIE_NAME].value
    context.add_cookies([{"name": settings.SESSION_COOKIE_NAME, "value": cookie, "url": base_url}])
    yield Browser(context.new_page())
    context.close()


def test_finger_that_scrolls_loads_nothing_and_a_tap_sends_one_request(phone, hover):
    """On a touch screen a scroll that starts on a link sends no request; a tap sends the one request of its click."""
    phone.goto(SALES)
    page = phone.page
    seen = xhrs(page)
    box = page.locator(ROW_LINK).nth(3).bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    finger = page.context.new_cdp_session(page)
    finger.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for step in range(1, 11):
        finger.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y - 30 * step}]})
    finger.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    assert quiet(page, seen)
    assert page.evaluate("scrollY") > 0
    phone.swap(lambda: page.locator(ROW_LINK).nth(3).tap())
    expect(page.locator("#sales_form")).to_be_visible()
    assert len(seen) == 1
    assert phone.kept
