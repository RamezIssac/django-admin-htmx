import re

import pytest
from django.test import override_settings

from tests.conftest import DELIVERIES, HX, MOVE, SALES
from tests.testapp.admin import site
from tests.testapp.models import Sales
from tests.testapp.seed import action

ROW = 'name="_selected_action"'

pytestmark = pytest.mark.usefixtures("data")


def test_changelist_renders(admin_client):
    """The test app's sales changelist answers 200."""
    assert admin_client.get(SALES).status_code == 200


def test_a1_content_answer(admin_client):
    """A1: the page title, the messages slot and the content block, the CSRF input, the management form, every row."""
    full = admin_client.get(DELIVERIES).content.decode()
    response = admin_client.get(DELIVERIES, headers=HX)
    body = response.content.decode()
    assert response["X-Admin-Htmx"] == "content"
    assert "<html" not in body
    assert body.startswith('<title>Select delivery to change | Django site admin</title><div id="admin-htmx-messages"')
    assert '<div id="content-main">' in body
    assert 'name="csrfmiddlewaretoken"' in body
    assert 'name="form-TOTAL_FORMS"' in body
    assert body.count(ROW) == full.count(ROW) == 20


def test_a2_other_requests_get_the_stock_page(admin_client):
    """A2: no HX-Request, a boosted request, a history restore and a popup each get the full page, unmarked."""
    for path, headers in [
        (SALES, {}),
        (SALES, {**HX, "HX-Boosted": "true"}),
        (SALES, {**HX, "HX-History-Restore-Request": "true"}),
        (SALES + "?_popup=1", HX),
    ]:
        response = admin_client.get(path, headers=headers)
        assert "<html" in response.content.decode()
        assert "X-Admin-Htmx" not in response


def test_request_for_the_page_region_gets_the_stock_page(admin_client, data):
    """An htmx request that targets the page region gets the stock page of the changelist and the change form."""
    for path in (SALES, f"{SALES}{data[0].pk}/change/", f"{SALES}add/"):
        response = admin_client.get(path, headers=MOVE)
        assert "X-Admin-Htmx" not in response
        assert '<main id="content-start"' in response.content.decode()
        assert "HX-Target" in response["Vary"]


def test_a3_action_redirects_to_itself_then_answers_content(admin_client, data):
    """A3: an action returning None answers 302 to the same path; following it gives the message in a content answer."""
    path = SALES + "?status__exact=draft"
    picked = [data[0].pk, data[1].pk]
    response = admin_client.post(path, action("mark_posted", *picked), headers=HX)
    assert response.status_code == 302
    assert response["Location"] == path
    followed = admin_client.get(path, headers=HX)
    assert followed["X-Admin-Htmx"] == "content"
    assert '<div id="admin-htmx-messages" hx-swap-oob="innerHTML">' in followed.content.decode()
    assert "2 posted." in followed.content.decode()
    assert Sales.objects.filter(pk__in=picked, status="posted").count() == 2


def test_a4_redirect_to_another_path_answers_hx_redirect(admin_client, data):
    """A4: a redirect away from the requested path (a saved form) answers 200 with HX-Redirect."""
    sales = data[2]
    form = {
        "slug": sales.slug,
        "date": "2025-01-01",
        "client": sales.client_id,
        "status": "draft",
        "value": "1",
        "items-TOTAL_FORMS": "0",
        "items-INITIAL_FORMS": "0",
        "_save": "Save",
    }
    response = admin_client.post(f"{SALES}{sales.pk}/change/", form, headers=HX)
    assert response.status_code == 200
    assert response["HX-Redirect"] == SALES


def test_a5_vary_on_every_response(admin_client, data):
    """A5: Vary names HX-Request on the full page, the fragment and the action redirect."""
    redirect = admin_client.post(SALES, action("mark_posted", data[0].pk))
    responses = [admin_client.get(SALES), admin_client.get(SALES, headers=HX), redirect]
    for response in responses:
        assert "HX-Request" in response["Vary"]


def test_a6_htmx_disabled(admin_client):
    """A6: an admin with ``htmx_enabled = False`` loads no script and answers htmx with the stock page."""
    page = admin_client.get("/admin/auth/group/").content.decode()
    assert "admin_htmx.js" not in page
    response = admin_client.get("/admin/auth/group/", headers=HX)
    assert "<html" in response.content.decode()
    assert "X-Admin-Htmx" not in response


def test_a7_media(admin_client):
    """A7: htmx, then admin_htmx.js deferred with its options; no htmx tag when HTMX_SCRIPT is None."""
    page = admin_client.get(SALES).content.decode()
    htmx = page.index('<script src="/static/django_htmx/htmx-2.min.js">')
    ours = page.index(
        '<script src="/static/admin_htmx/admin_htmx.js" data-admin-root="/admin/" data-native-actions="export_csv" defer>'
    )
    assert htmx < ours
    assert '<link href="/static/admin_htmx/admin_htmx.css"' in page
    with override_settings(ADMIN_HTMX={"HTMX_SCRIPT": None}):
        page = admin_client.get(SALES).content.decode()
    assert "htmx-2.min.js" not in page
    assert "admin_htmx/admin_htmx.js" in page


def test_page_moves_switched_off(admin_client, monkeypatch):
    """``htmx_page_moves = False`` prints ``data-page-moves="off"`` on the script tag."""
    assert "data-page-moves" not in admin_client.get(SALES).content.decode()
    monkeypatch.setattr(site.get_model_admin(Sales), "htmx_page_moves", False)
    assert 'data-native-actions="export_csv" data-page-moves="off" defer>' in admin_client.get(SALES).content.decode()


def test_template_without_messages_block(admin_client, monkeypatch):
    """A template without a ``messages`` block answers with an empty messages slot."""
    monkeypatch.setattr(site.get_model_admin(Sales), "change_list_template", "testapp/bare_change_list.html")
    body = admin_client.get(SALES, headers=HX).content.decode()
    assert re.fullmatch(
        r'<div id="admin-htmx-messages" hx-swap-oob="innerHTML"></div><div id="content-main">30 sales</div>\s*', body
    )


def test_template_without_content_block(admin_client, monkeypatch):
    """A template without a ``content`` block keeps the stock response."""
    monkeypatch.setattr(site.get_model_admin(Sales), "change_list_template", "testapp/no_content_change_list.html")
    response = admin_client.get(SALES, headers=HX)
    assert "X-Admin-Htmx" not in response
    assert response.content.decode().strip() == "<p>30 sales</p>"
