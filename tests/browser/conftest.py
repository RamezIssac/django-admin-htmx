import os

import pytest
from django.conf import settings

pytest.importorskip("pytest_playwright", reason="browser tests need the browser dependency group")
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")  # the Playwright sync API runs an event loop

from tests.testapp.seed import seed

MESSAGES = "#admin-htmx-messages"


@pytest.fixture(scope="session")
def base_url(live_server):
    """Relative paths given to ``page.goto`` resolve against the live server."""
    return live_server.url


@pytest.fixture
def data(transactional_db):
    """250 sales (three pages of 100), 5 clients and 30 deliveries, committed for the live server."""
    return seed(clients=5, sales=250, items=3, deliveries=30)


@pytest.fixture
def admin(page, base_url, admin_client, data):
    """A browser page logged in as a superuser."""
    cookie = admin_client.cookies[settings.SESSION_COOKIE_NAME].value
    page.context.add_cookies([{"name": settings.SESSION_COOKIE_NAME, "value": cookie, "url": base_url}])
    page.set_default_timeout(10_000)
    return Browser(page)


class Browser:
    """A page with the markers that tell a swap from a page load and from a replaced document."""

    def __init__(self, page):
        """Wrap a Playwright page."""
        self.page = page

    def goto(self, path):
        """Open ``path`` and set the markers."""
        self.page.goto(path)
        self.page.evaluate("window.__marker = document.documentElement.dataset.marker = 'kept'")

    def swap(self, act):
        """Run ``act`` and wait until htmx has settled the swapped region."""
        self.page.evaluate(
            "() => { window.__settled = new Promise(r => addEventListener('htmx:afterSettle', r, {once: true})) }"
        )
        act()
        self.page.evaluate("window.__settled")

    def run_action(self, name, rows=2):
        """Tick the first ``rows`` rows, choose action ``name``, press Run and return the ticked primary keys."""
        boxes = self.page.locator("tr input.action-select").all()[:rows]
        for box in boxes:
            box.check()
        self.page.select_option("select[name=action]", name)
        self.page.click("button[name=index]")
        return [box.get_attribute("value") for box in boxes]

    @property
    def kept(self):
        """True while the document of ``goto`` is the one shown: no page load, no replaced document."""
        return self.page.evaluate("window.__marker + document.documentElement.dataset.marker") == "keptkept"

    @property
    def query(self):
        """The query string of the address bar."""
        return self.page.evaluate("location.search")
