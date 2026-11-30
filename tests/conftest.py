import pytest

from tests.testapp.seed import seed

HX = {"HX-Request": "true"}
SALES = "/admin/testapp/sales/"
DELIVERIES = "/admin/testapp/delivery/"


def action(name, *pks, **extra):
    """POST data that runs action ``name`` on the sales ``pks`` with the Run button."""
    return {"action": name, "index": "0", "_selected_action": pks, **extra}


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    """Uploaded files go to a temporary folder."""
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def data(db):
    """A small data set: 5 clients, 30 sales, 3 items on the first sale, 25 deliveries."""
    return seed(clients=5, sales=30, items=3, deliveries=25)
