import pytest
from django.contrib.auth.models import Permission, User

from tests.conftest import HX, MOVE, SALES
from tests.testapp.models import Client, Sales
from tests.testapp.seed import action

DIALOG_HEADERS = {
    "X-Admin-Htmx": "dialog",
    "HX-Retarget": "#admin-htmx-dialog-body",
    "HX-Reselect": "#admin-htmx-dialog-content",
    "HX-Reswap": "innerHTML",
    "HX-Push-Url": "false",
}

pytestmark = pytest.mark.usefixtures("data")


def assert_dialog(response, title):
    """``response`` is a dialog answer titled ``title``: the five headers, the messages slot, the wrapped block."""
    body = response.content.decode()
    assert {name: response.get(name) for name in DIALOG_HEADERS} == DIALOG_HEADERS
    assert body.startswith('<div id="admin-htmx-messages" hx-swap-oob="innerHTML">')
    assert f'<div id="admin-htmx-dialog-content" data-title="{title}">' in body
    assert "<html" not in body
    return body


def test_a11_delete_confirmation_is_a_dialog(admin_client, data):
    """A11: the delete confirmation answers with the dialog headers and its confirmation form."""
    body = assert_dialog(admin_client.get(f"{SALES}{data[0].pk}/delete/", headers=HX), "Delete")
    assert '<form method="post">' in body
    assert 'name="csrfmiddlewaretoken"' in body


def test_a11_history_is_a_dialog(admin_client, data):
    """A11: the object history answers with the dialog headers."""
    body = assert_dialog(admin_client.get(f"{SALES}{data[0].pk}/history/", headers=HX), f"Change history: {data[0]}")
    assert 'id="change-history"' in body


def test_dialog_answers_any_target(admin_client, data):
    """The delete confirmation and the history answer a request for the page region with a dialog too."""
    assert_dialog(admin_client.get(f"{SALES}{data[0].pk}/delete/", headers=MOVE), "Delete")
    assert_dialog(admin_client.get(f"{SALES}{data[0].pk}/history/", headers=MOVE), f"Change history: {data[0]}")


def test_a11_delete_selected_is_a_dialog(admin_client, data):
    """A11: the ``delete_selected`` confirmation page answers with the dialog headers."""
    response = admin_client.post(SALES, action("delete_selected", data[0].pk, data[1].pk), headers=HX)
    body = assert_dialog(response, "Delete multiple objects")
    assert body.count('name="_selected_action"') == 2
    assert 'name="post" value="yes"' in body


def test_a11_dialogs_without_htmx_are_stock_pages(admin_client, data):
    """Without HX-Request the delete confirmation and the history are whole pages."""
    for path in (f"{SALES}{data[0].pk}/delete/", f"{SALES}{data[0].pk}/history/"):
        response = admin_client.get(path)
        assert "<html" in response.content.decode()
        assert "X-Admin-Htmx" not in response


def test_a12_delete_answers_hx_redirect(admin_client, data):
    """A12: the confirmed delete answers HX-Redirect to the changelist, deletes, and leaves the success message."""
    sales = data[0]
    response = admin_client.post(f"{SALES}{sales.pk}/delete/", {"post": "yes"}, headers=HX)
    assert response.status_code == 200
    assert response["HX-Redirect"] == SALES
    assert not Sales.objects.filter(pk=sales.pk).exists()
    assert f"The sales “{sales}” was deleted successfully." in admin_client.get(SALES).content.decode()


def test_a13_without_delete_permission_is_forbidden(client, data):
    """A13: a staff user without delete permission gets the stock 403."""
    user = User.objects.create_user("clerk", password="pw", is_staff=True)
    user.user_permissions.add(*Permission.objects.filter(codename__in=["view_sales", "change_sales"]))
    client.force_login(user)
    assert client.get(f"{SALES}{data[0].pk}/delete/", headers=HX).status_code == 403


def test_a13_protected_object_explains_without_a_form(admin_client):
    """A13: deleting a client that sales protect shows the stock explanation in the dialog, with no form."""
    protected = Client.objects.filter(sales__isnull=False).first()
    response = admin_client.get(f"/admin/testapp/client/{protected.pk}/delete/", headers=HX)
    body = assert_dialog(response, "Cannot delete client")
    assert "would require deleting the following protected related objects" in body
    assert "<form" not in body
