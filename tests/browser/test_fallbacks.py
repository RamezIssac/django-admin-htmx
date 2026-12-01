import re

import pytest
from playwright.sync_api import expect

from tests.conftest import SALES

ROWS = "#result_list tbody tr"


def run_on_first_row(page, action):
    """Tick the first row, choose ``action`` and press Run."""
    page.locator("tr input.action-select").first.check()
    page.select_option("select[name=action]", action)
    page.click("button[name=index]")


@pytest.mark.parametrize(
    "action, shown", [("confirm_page", "Set 1 sales back to draft?"), ("fail", "Server Error (500)")]
)
def test_back_after_a_replaced_document_returns_to_the_list(admin, action, shown):
    """Back after a POST answered with a whole page (rendered action page, 500) returns to the list, reloaded."""
    page = admin.page
    page.goto("/admin/")
    admin.goto(SALES)
    run_on_first_row(page, action)
    expect(page.get_by_text(shown)).to_be_visible()
    page.go_back()
    expect(page).to_have_url(re.compile(re.escape(SALES) + "$"))
    expect(page.locator(ROWS)).to_have_count(100)


def test_fallback_answers_log_no_htmx_errors(admin):
    """An error page shown through the fallback leaves no htmx error in the console."""
    page = admin.page
    errors = []
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
    admin.goto(SALES)
    run_on_first_row(page, "fail")
    expect(page.get_by_text("Server Error (500)")).to_be_visible()
    assert [text for text in errors if not text.startswith("Failed to load resource")] == []
