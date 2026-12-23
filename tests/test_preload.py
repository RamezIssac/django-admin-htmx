"""Preload requests (``HX-Preloaded``): the answer of a move, and no message shown, stored or consumed."""

from django.core.checks import run_checks

from tests.conftest import MOVE, SALES
from tests.testapp.admin import site
from tests.testapp.models import Sales

PRELOAD = {**MOVE, "HX-Preloaded": "true"}


def test_preload_gets_the_page_a_move_gets(admin_client, data):
    """A preload request gets the stock page, as a move does, and the answer varies on the header."""
    response = admin_client.get(SALES, headers=PRELOAD)
    assert response.status_code == 200
    assert 'id="content-start"' in response.content.decode()
    assert "HX-Preloaded" in response["Vary"]


def test_message_that_waits_survives_a_preload(admin_client, data):
    """A preload that finds a message waiting answers 204 and consumes nothing: the next page shows the message."""
    assert admin_client.get(f"{SALES}remind/").status_code == 204
    for _ in range(2):
        response = admin_client.get(f"{SALES}{data[0].pk}/change/", headers=PRELOAD)
        assert (response.status_code, response.content) == (204, b"")
    assert "Reminder." in admin_client.get(SALES).content.decode()
    assert "Reminder." not in admin_client.get(SALES).content.decode()


def test_message_of_a_preload_is_not_stored(admin_client, data):
    """A preload whose view adds a message (a deleted object) answers 204 and stores nothing; the move stores it."""
    gone = f"{SALES}{data[0].pk}/change/"
    data[0].delete()
    assert admin_client.get(gone, headers=PRELOAD).status_code == 204
    assert "Perhaps it was deleted?" not in admin_client.get(SALES).content.decode()
    assert admin_client.get(gone, headers=MOVE)["HX-Redirect"] == "/admin/"
    assert "Perhaps it was deleted?" in admin_client.get(SALES).content.decode()


def test_media_names_the_gesture(admin_client, monkeypatch):
    """The script tag carries ``data-preload`` for hover and off, and nothing for the default, press."""
    assert "data-preload" not in admin_client.get(SALES).content.decode()
    for value in ("hover", "off"):
        monkeypatch.setattr(site.get_model_admin(Sales), "htmx_preload", value)
        assert f'data-preload="{value}"' in admin_client.get(SALES).content.decode()


def test_e004_fires_for_an_unknown_gesture(monkeypatch):
    """E004 names the admin whose ``htmx_preload`` is none of press, hover and off, and clears for each of them."""
    sales = site.get_model_admin(Sales)
    for value in ("press", "hover", "off"):
        monkeypatch.setattr(sales, "htmx_preload", value)
        assert sales.check() == []
    monkeypatch.setattr(sales, "htmx_preload", True)
    [error] = sales.check()
    assert (error.id, error.obj.__name__) == ("admin_htmx.E004", "SalesAdmin")
    assert error.msg == "htmx_preload is True."
    assert error.hint == 'Set htmx_preload to "press", "hover" or "off".'
    assert "admin_htmx.E004" in [message.id for message in run_checks()]
