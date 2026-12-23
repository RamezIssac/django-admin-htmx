import json

import pytest
from django.contrib.admin.models import LogEntry

from tests.conftest import HX, SALES, slots
from tests.testapp.models import Sales
from tests.testapp.seed import sales_form

pytestmark = pytest.mark.usefixtures("data")


def test_a16_errors_answer(admin_client, data):
    """A16: one out-of-band element per error, with the ids of the main form, the inline rows and the formset."""
    before = Sales.objects.count()
    form = sales_form(data[0].client_id, ("A", "-5", "1"), ("A", "1", "1"), ("free", "1", "5"), slug="bad", date="no")
    response = admin_client.post(f"{SALES}add/", form, headers=HX)
    assert response.status_code == 200
    assert response["X-Admin-Htmx"] == "errors"
    assert response["HX-Reswap"] == "none"
    assert response["HX-Push-Url"] == "false"
    assert "admin-htmx:errors" in json.loads(response["HX-Trigger"])
    assert slots(response) == {
        "errors-__note__": ("", "Please correct the errors below."),
        "errors-date": ("id_date", "Enter a valid date."),
        "errors-__all__": ("", "Slug must start with S-."),
        "errors-items-__all__": ("items-group", "Each product appears once."),
        "errors-items-0-quantity": ("id_items-0-quantity", "Ensure this value is greater than or equal to 0."),
        "errors-items-2-__all__": ("id_items-2-product", "A free product has no price."),
    }
    assert Sales.objects.count() == before


@pytest.mark.parametrize(
    "button, destination",
    [("_save", SALES), ("_continue", SALES + "{pk}/change/"), ("_addanother", SALES + "add/")],
)
def test_a17_valid_post_answers_hx_redirect(admin_client, data, button, destination):
    """A17: a saved form answers HX-Redirect to the stock destination; the object, its items and one LogEntry exist."""
    form = sales_form(data[0].client_id, ("A", "2", "3"), ("B", "1", "4"), **{button: "1"})
    response = admin_client.post(f"{SALES}add/", form, headers=HX)
    saved = Sales.objects.get(slug="S-900")
    assert response["HX-Redirect"] == destination.format(pk=saved.pk)
    assert saved.items.count() == 2
    assert LogEntry.objects.filter(object_id=str(saved.pk)).count() == 1


def test_a18_save_as_new_and_page_requests_get_the_stock_page(admin_client, data):
    """A18: an invalid ``_saveasnew``, and an invalid POST without HX-Request, get the stock page."""
    change = f"{SALES}{data[0].pk}/change/"
    for headers, extra in [(HX, {"_saveasnew": "1"}), ({}, {})]:
        response = admin_client.post(change, sales_form(data[0].client_id, slug="bad", **extra), headers=headers)
        assert "X-Admin-Htmx" not in response
        assert "<html" in response.content.decode()


def test_change_form_get_is_a_content_answer(admin_client, data):
    """An htmx GET of the change form answers with its content block."""
    response = admin_client.get(f"{SALES}{data[0].pk}/change/", headers=HX)
    assert response["X-Admin-Htmx"] == "content"
    assert '<div id="content-main">' in response.content.decode()


def test_a21_errors_answer_is_small(admin_client, data):
    """A21: the errors answer for 3 errors, the note and one element per error, is under 1,000 bytes."""
    form = sales_form(data[0].client_id, ("A", "-5", "1"), slug="bad", date="no")
    response = admin_client.post(f"{SALES}{data[0].pk}/change/", form, headers=HX)
    assert len(slots(response)) == 4
    assert len(response.content) < 1000


def test_errors_answer_starts_with_the_note(admin_client, data):
    """The stock error note comes first, in the singular for one error."""
    response = admin_client.post(f"{SALES}add/", sales_form(data[0].client_id, date="no"), headers=HX)
    assert next(iter(slots(response).items())) == ("errors-__note__", ("", "Please correct the error below."))
    assert '<p class="errornote">Please correct the error below.</p>' in response.content.decode()


def test_field_with_several_inputs_is_anchored_at_its_first_input(admin_client, admin_user):
    """A split date and time (``date_joined_0``, ``date_joined_1``) has one slot, anchored at its first input."""
    form = {"username": "admin", "date_joined_0": "no", "date_joined_1": "10:00:00"}
    response = admin_client.post(f"/admin/auth/user/{admin_user.pk}/change/", form, headers=HX)
    assert slots(response)["errors-date_joined"] == ("id_date_joined_0", "Enter a valid date.")
