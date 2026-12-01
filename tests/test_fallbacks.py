import pytest

from tests.conftest import HX, SALES
from tests.testapp.seed import action

pytestmark = pytest.mark.usefixtures("data")


def test_popup_post_gets_the_stock_response(admin_client, data):
    """A POST carrying ``_popup`` is answered like a page request: the action redirect stays a 302."""
    response = admin_client.post(SALES, action("mark_posted", data[0].pk, _popup="1"), headers=HX)
    assert response.status_code == 302
    assert "HX-Redirect" not in response


def test_rendered_response_passes_through(admin_client, data):
    """An action returning a rendered HttpResponse reaches the browser unchanged."""
    response = admin_client.post(SALES, action("confirm_page", data[0].pk, data[1].pk), headers=HX)
    assert "X-Admin-Htmx" not in response
    assert "Set 2 sales back to draft?" in response.content.decode()


def test_file_response_passes_through(admin_client, data):
    """An action returning a file reaches the browser unchanged."""
    response = admin_client.post(SALES, action("export_csv", data[0].pk, data[1].pk), headers=HX)
    assert response["Content-Type"] == "text/csv"
    assert "X-Admin-Htmx" not in response
    assert response.content.decode().startswith("slug,date,value\n")


def test_admin_without_the_mixin_is_untouched(admin_client):
    """An admin without the mixin answers htmx with its stock page and adds no Vary."""
    response = admin_client.get("/admin/testapp/tag/", headers=HX)
    assert "<html" in response.content.decode()
    assert "HX-Request" not in response.get("Vary", "")
