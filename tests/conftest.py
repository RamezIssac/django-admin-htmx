import re

import pytest
from django.utils.html import strip_tags

from tests.testapp.seed import seed

HX = {"HX-Request": "true", "HX-Target": "content-main"}  # a request of the script for the content region
MOVE = {"HX-Request": "true", "HX-Target": "content-start"}  # a request of the script for the page region
SALES = "/admin/testapp/sales/"
CLIENTS = "/admin/testapp/client/"
DELIVERIES = "/admin/testapp/delivery/"
LIVE = "/live/testapp/sales/"  # the sales admin with live validation switched on
THEMES = {"stock": [], "jazzy-tabler": ["jazzy_tabler"]}


@pytest.fixture(params=THEMES)
def theme(request, settings):
    """The admin theme in front of the stock one, whichever theme the settings module starts with."""
    stock = [app for app in settings.INSTALLED_APPS if app != "jazzy_tabler"]
    settings.INSTALLED_APPS = [*THEMES[request.param], *stock]
    return request.param


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    """Uploaded files go to a temporary folder."""
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def data(db):
    """A small data set: 5 clients, 30 sales, 3 items on the first sale, 25 deliveries."""
    return seed(clients=5, sales=30, items=3, deliveries=25)


def slots(response):
    """``{slot id: (anchor, error text)}`` of an errors answer."""
    found = re.findall(
        r'<div id="(errors-[^"]+)" data-anchor="([^"]*)" hx-swap-oob="innerHTML">(.*?)</div>', response.content.decode()
    )
    return {slot: (anchor, strip_tags(html)) for slot, anchor, html in found}
