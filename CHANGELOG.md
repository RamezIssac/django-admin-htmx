# Changelog

## 0.1.0a1 (unreleased)

- Package skeleton: `admin_htmx` app, the `ADMIN_HTMX` setting with its `HTMX_SCRIPT` key, and the system checks
  `admin_htmx.E001` (HtmxMiddleware missing) and `admin_htmx.E002` (django_htmx missing for the default script).
- `HtmxAdminMixin`: an htmx request to the changelist answers with the `content` block of the page's own template and
  the messages out of band (D1, D2). Actions and list_editable saves follow their redirect into the same answer; a
  saved form answers with `HX-Redirect` (D3, D6). Every fragment carries `X-Admin-Htmx`; any other answer reaches the
  browser as a page (D8).
- `admin_htmx.js`: document-level click and submit listeners, history reloads on Back (D4, D7), stock widgets
  re-initialised after a swap, `htmx_native_actions` for file downloads (D9).
- Dialogs: the delete confirmation, the object history and action pages (`delete_selected`) answer with the
  `content` block retargeted into a `<dialog>` (D3); a confirmed delete answers with `HX-Redirect` (D6). The change
  form's Delete and History links open the dialog; `data-admin-htmx="dialog"` opts other links in.
- Errors answers: an invalid add or change form answers with one out-of-band element per error and nothing else (D5).
  The page keeps the form as typed; the script clears the previous errors and creates the slots a theme does not
  provide (theme contract C3).
- Page titles: the content answer carries the page's `<title>`, which htmx moves into the page head; a boosted request
  (`HX-Boosted`) gets the whole page. `tests/test_titles.py` checks `<title>`, the meta tags and the heading of every
  admin page on the stock theme and django-jazzy-tabler (theme contract C6, C7).
- `scripts/measure_fragments.py`, `examples/demo`, `docs/DESIGN.md`, `docs/DECISIONS.md`, `docs/theme-contract.md`.
