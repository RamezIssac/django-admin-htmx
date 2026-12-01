from django.contrib.auth.models import Group, User
from playwright.sync_api import expect

from tests.conftest import SALES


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
