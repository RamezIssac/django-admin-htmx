from django.contrib.auth.models import Group, User
from playwright.sync_api import expect

from tests.conftest import CLIENTS, SALES
from tests.testapp.models import Client


def test_a19_errors_appear_at_their_fields(admin, data, tmp_path):
    """A19: errors land at their fields without a page load; typed values, an added row, a file and widgets stay."""
    sales = data[0]
    admin.page.set_viewport_size({"width": 1280, "height": 600})
    admin.goto(f"{SALES}{sales.pk}/change/")
    page = admin.page
    attachment = tmp_path / "terms.txt"
    attachment.write_text("terms")
    page.set_input_files("#id_attachment", attachment)
    page.fill("#id_slug", "bad")
    page.fill("#id_date", "no")
    page.fill("#id_items-0-quantity", "-5")
    page.click("#items-group .add-row a")
    page.fill("#id_items-3-product", "added")
    shortcuts = page.locator(".datetimeshortcuts").count()
    client = page.input_value("#id_client")
    admin.swap(lambda: page.click("[name=_save]"))
    expect(page.locator("#errors-date")).to_have_text("Enter a valid date.")
    expect(page.locator("#errors-__all__")).to_have_text("Slug must start with S-.")
    expect(page.locator("#errors-items-0-quantity")).to_have_text("Ensure this value is greater than or equal to 0.")
    expect(page.locator("#errors-date")).to_be_in_viewport()
    assert admin.kept
    expect(page.locator("#id_slug")).to_have_value("bad")
    expect(page.locator("#id_items-3-product")).to_have_value("added")
    expect(page.locator("#id_client")).to_have_value(client)
    expect(page.locator(".datetimeshortcuts")).to_have_count(shortcuts)
    assert page.eval_on_selector("#id_attachment", "input => input.files.length") == 1

    page.fill("#id_date", "2025-02-03")
    admin.swap(lambda: page.click("[name=_save]"))
    expect(page.locator("#errors-date")).to_be_empty()
    expect(page.locator("#errors-__all__")).to_have_text("Slug must start with S-.")

    page.fill("#id_slug", "S-777")
    page.fill("#id_items-0-quantity", "1")
    with page.expect_navigation():
        page.click("[name=_save]")
    expect(page.locator("ul.messagelist")).to_contain_text("was changed successfully")
    sales.refresh_from_db()
    assert sales.slug == "S-777"
    assert sales.attachment.name.startswith("attachments/terms")
    assert sales.items.filter(product="added").exists()


def test_a20_filter_horizontal_choices_survive_an_error_and_save(admin):
    """A20: groups moved in filter_horizontal stay chosen after an errors answer and are saved."""
    groups = Group.objects.bulk_create(Group(name=name) for name in ("buyers", "sellers", "auditors"))
    user = User.objects.create_user("carol", password="pw")
    admin.goto(f"/admin/auth/user/{user.pk}/change/")
    page = admin.page
    page.select_option("#id_groups_from", [str(groups[0].pk), str(groups[2].pk)])
    page.click("#id_groups_add")
    page.fill("#id_username", "bad name!")
    admin.swap(lambda: page.click("[name=_save]"))
    expect(page.locator("#errors-username")).not_to_be_empty()
    expect(page.locator("#id_groups_to option")).to_have_count(2)
    assert admin.kept
    page.fill("#id_username", "carol")
    with page.expect_navigation():
        page.click("[name=_save]")
    assert set(user.groups.values_list("name", flat=True)) == {"buyers", "auditors"}


def test_errors_answer_logs_no_console_error(admin, data):
    """The first errors answer on the stock theme, whose slots the script creates, leaves the console clean."""
    page = admin.page
    errors = []
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    admin.goto(f"{SALES}{data[0].pk}/change/")
    page.select_option("#id_client", "")
    page.fill("#id_date", "no")
    page.fill("#id_items-0-quantity", "-5")
    admin.swap(lambda: page.click("[name=_save]"))
    expect(page.locator("#errors-client")).to_have_text("This field is required.")
    expect(page.locator("#errors-items-0-quantity")).not_to_be_empty()
    assert errors == []


def test_error_note_sits_above_the_non_field_errors(admin, data):
    """The errors answer shows the stock note once, above the non-field errors, on every answer."""
    admin.goto(f"{SALES}{data[0].pk}/change/")
    page = admin.page
    page.fill("#id_date", "no")
    admin.swap(lambda: page.click("[name=_save]"))
    expect(page.locator("#errors-__note__ .errornote")).to_have_text("Please correct the error below.")
    page.fill("#id_slug", "bad")
    admin.swap(lambda: page.click("[name=_save]"))
    expect(page.locator(".errornote")).to_have_count(1)
    expect(page.locator(".errornote")).to_have_text("Please correct the errors below.")
    assert page.eval_on_selector("#errors-__note__", "note => note.nextElementSibling.id") == "errors-__all__"
    assert admin.kept


def test_error_slot_goes_after_a_field_without_a_row(admin, data):
    """A field with no ``.form-row`` or ``td`` around it gets its error slot after it, visible."""
    admin.goto(f"{SALES}{data[0].pk}/change/")
    page = admin.page
    page.evaluate("document.querySelector('#sales_form').append(document.querySelector('#id_date'))")
    page.fill("#id_date", "no")
    admin.swap(lambda: page.click("[name=_save]"))
    expect(page.locator("#errors-date")).to_have_text("Enter a valid date.")
    expect(page.locator("#errors-date")).to_be_visible()
    assert page.eval_on_selector("#id_date", "field => field.nextElementSibling.id") == "errors-date"


def test_error_in_a_collapsed_fieldset_is_shown(admin, data):
    """An error inside a closed ``<details>`` opens it, and ``admin-htmx:errors-placed`` names the filled slots."""
    client = Client.objects.first()
    admin.goto(f"{CLIENTS}{client.pk}/change/")
    page = admin.page
    page.evaluate(
        "addEventListener('admin-htmx:errors-placed', e => { window.__placed = e.detail.slots.map(slot => slot.id) })"
    )
    page.click("fieldset details summary")
    page.fill("#id_notes", "bad")
    page.click("fieldset details summary")
    expect(page.locator("#id_notes")).to_be_hidden()
    admin.swap(lambda: page.click("[name=_save]"))
    expect(page.locator("#errors-notes")).to_have_text("Notes cannot be bad.")
    expect(page.locator("#errors-notes")).to_be_visible()
    assert page.evaluate("window.__placed") == ["errors-__note__", "errors-notes"]
    assert admin.kept


def test_errors_a_page_load_printed_are_replaced(admin, data):
    """Errors printed by a page (an invalid form submitted as a page request) give way to the next errors answer."""
    client = Client.objects.first()
    admin.goto(f"{CLIENTS}{client.pk}/change/")
    page = admin.page
    page.evaluate("document.querySelector('#client_form').dataset.adminHtmx = 'off'")
    page.fill("#id_name", "")
    with page.expect_navigation():
        page.click("[name=_save]")
    expect(page.locator(".field-name ul.errorlist")).to_have_text("This field is required.")
    page.fill("#id_name", "Renamed")
    page.locator("fieldset details").evaluate("fold => { fold.open = true }")
    page.fill("#id_notes", "bad")
    admin.swap(lambda: page.click("[name=_save]"))
    expect(page.locator("#errors-notes")).to_have_text("Notes cannot be bad.")
    expect(page.locator(".errornote")).to_have_count(1)
    expect(page.locator(".field-name ul.errorlist")).to_have_count(0)
    expect(page.locator(".field-name.errors")).to_have_count(0)
