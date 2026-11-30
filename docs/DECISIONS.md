# Decisions and the tests that enforce them

The decisions are written in [DESIGN.md](DESIGN.md#decisions).

| Id | Enforced by |
|---|---|
| D1 | `tests/test_changelist.py::test_a1_content_answer`, `::test_template_without_content_block` |
| D2 | `tests/test_changelist.py::test_a1_content_answer`, `::test_template_without_messages_block`, `::test_a3_action_redirects_to_itself_then_answers_content` |
| D3 | `tests/test_changelist.py::test_a1_content_answer`, `::test_a4_redirect_to_another_path_answers_hx_redirect`, `tests/test_dialogs.py` (the five dialog headers) |
| D4 | `tests/browser/test_changelist.py`, `tests/browser/test_dialogs.py` (every test drives the document-level listeners) |
| D5 | `tests/test_changeform.py::test_a16_errors_answer`, `::test_a21_errors_answer_is_small`, `tests/browser/test_changeform.py` |
| D6 | `tests/test_changelist.py::test_a4_redirect_to_another_path_answers_hx_redirect`, `tests/test_dialogs.py::test_a12_delete_answers_hx_redirect`, `tests/test_changeform.py::test_a17_valid_post_answers_hx_redirect` |
| D7 | `tests/browser/test_changelist.py::test_a8_back_reloads_the_previous_url`, `tests/test_changelist.py::test_a2_other_requests_get_the_stock_page` |
| D8 | `tests/test_fallbacks.py`, `tests/browser/test_fallbacks.py`, `tests/browser/test_changelist.py::test_a9_unlisted_file_action_shows_a_notice`, `::test_a9_rendered_action_page_replaces_the_document` |
| D9 | `tests/browser/test_changelist.py::test_a9_native_action_downloads_the_file`, `tests/test_changelist.py::test_a7_media` |
| D10 | `tests/test_changelist.py::test_a7_media` |
| D11 | `tests/browser/test_changelist.py` (stock theme, no selector settings) |
