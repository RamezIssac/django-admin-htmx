import pytest

from tests.testapp.seed import seed

HX = {"HX-Request": "true", "HX-Target": "content-main"}  # a request of the script for the content region
MOVE = {"HX-Request": "true", "HX-Target": "content-start"}  # a request of the script for the page region
SALES = "/admin/testapp/sales/"
CLIENTS = "/admin/testapp/client/"
DELIVERIES = "/admin/testapp/delivery/"


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    """Uploaded files go to a temporary folder."""
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def data(db):
    """A small data set: 5 clients, 30 sales, 3 items on the first sale, 25 deliveries."""
    return seed(clients=5, sales=30, items=3, deliveries=25)
