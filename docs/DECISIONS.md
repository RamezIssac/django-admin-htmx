# Decisions and the tests that enforce them

The decisions are written in [DESIGN.md](DESIGN.md#decisions).

| Id | Enforced by |
|---|---|
| D1 | `tests/test_changelist.py::test_a1_content_answer`, `::test_template_without_content_block` |
| D2 | `tests/browser/test_changelist.py::test_changelist_controls_place_the_page_region`, `::test_changelist_controls_without_page_moves_get_content_answers`, `tests/test_changelist.py::test_a1_content_answer`, `::test_template_without_messages_block`, `::test_a3_action_redirects_to_itself_then_answers_content` |
| D3 | `tests/test_changelist.py::test_a1_content_answer`, `::test_request_for_the_page_region_gets_the_stock_page`, `::test_a4_redirect_to_another_path_answers_hx_redirect`, `tests/test_dialogs.py` (the five dialog headers), `::test_dialog_answers_any_target` |
| D4 | `tests/browser/test_changelist.py`, `tests/browser/test_dialogs.py` (every test drives the document-level listeners) |
| D5 | `tests/test_changeform.py::test_a16_errors_answer`, `::test_a21_errors_answer_is_small`, `tests/browser/test_changeform.py`, `tests/test_password.py::test_invalid_post_answers_with_errors_only` |
| D6 | `tests/browser/test_pages.py::test_save_options_move_without_a_page_load`, `::test_save_as_new_moves_to_the_new_object`, `::test_page_moves_off_saves_with_a_page_load`, `tests/browser/test_moves.py::test_row_link_places_the_form_with_its_chrome_and_widgets`, `::test_sidebar_link_moves_to_another_admin`, `::test_page_moves_off_loads_the_page`, `::test_theme_without_a_page_region_loads_the_page`, `tests/browser/test_dialogs.py::test_a14_delete_link_opens_the_dialog`, `tests/test_changelist.py::test_a4_redirect_to_another_path_answers_hx_redirect`, `::test_page_moves_switched_off`, `tests/test_dialogs.py::test_a12_delete_answers_hx_redirect`, `tests/test_changeform.py::test_a17_valid_post_answers_hx_redirect`, `tests/browser/test_password.py::test_password_page_moves_and_answers_errors` |
| D7 | `tests/browser/test_moves.py::test_back_and_forward_fetch_the_page_again`, `::test_back_restores_the_scroll_position`, `::test_back_to_a_deleted_object_shows_where_the_server_sends_it`, `tests/browser/test_changelist.py::test_a8_back_shows_the_previous_url`, `::test_a8_back_reloads_without_a_page_region`, `tests/test_changelist.py::test_a2_other_requests_get_the_stock_page` |
| D8 | `tests/browser/test_pages.py::test_page_answer_is_placed_in_the_page_region`, `::test_stylesheets_load_before_the_region_is_placed`, `tests/browser/test_moves.py::test_script_a_move_loads_gets_the_admin_jquery`, `::test_file_behind_a_link_is_downloaded`, `tests/test_fallbacks.py`, `tests/browser/test_fallbacks.py`, `tests/browser/test_changelist.py::test_a9_unlisted_file_action_shows_a_notice`, `::test_a9_rendered_action_page_replaces_the_document` |
| D9 | `tests/browser/test_changelist.py::test_a9_native_action_downloads_the_file`, `tests/test_changelist.py::test_a7_media` |
| D10 | `tests/test_changelist.py::test_a7_media` |
| D11 | `tests/browser/test_changelist.py` (stock theme, no selector settings) |
| D12 | `tests/browser/test_moves.py::test_page_that_cannot_be_placed_replaces_the_document` (`htmx_enabled = False`, an admin without the mixin, the index, a 404), `::test_login_redirect_replaces_the_document`, `::test_server_error_replaces_the_document`, `::test_move_to_an_admin_with_page_moves_off_replaces_the_document`, `tests/browser/test_pages.py::test_theme_without_a_page_region_replaces_the_document`, `::test_page_moves_off_replaces_the_document` |
| D13 | `tests/test_password.py::test_page_prints_the_script_in_its_head`, `::test_own_template_is_kept`, `::test_switched_off_keeps_the_stock_page`, `tests/browser/test_password.py` |
