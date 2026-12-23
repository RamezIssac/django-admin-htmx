# Changelog

## Unreleased

- The user password page of a `UserAdmin` with the mixin takes part in page moves: from the change form, Back, and
  after the save. An invalid form answers with its errors only. The answer carries the error note and the form's
  error messages; no typed password travels back. The page prints the admin's media through
  `admin_htmx/page_with_media.html`, which extends the page's own template (D13). `htmx_enabled = False` and
  `htmx_page_moves = False` keep the stock page, without the script.
- Development: the `dev` group pins `django-jazzy-tabler==0.4.2`. `uvx nox -s tests_browser_jazzy` runs the browser
  tests on it.

## 0.2.0a1 (2026-12-22)

After the upgrade from 0.1.0a1:

- Stock admin: moves between the pages of admins with the mixin happen without a page load, with no setting to add.
  Note: set `htmx_page_moves = False` on an admin whose page has a script that binds only at page load, not left at the
  default, because a page move places the page without a load event.
- Your own htmx calls to a changelist: send `HX-Target: content-main` to keep the content answer.
- django-jazzy-tabler: page moves need its 0.4.2, which prints the page region. On 0.4.1 and earlier the document has
  no `#content-start`: moves between pages stay page loads, as in 0.1.0a1.
- Other themes: moves between pages stay page loads until the theme prints `#content-start` (theme contract C8 to
  C11).

- Page moves (D6, reversed): moves between the pages of admins with the mixin travel by htmx. The script follows
  `HX-Redirect` and every link under the admin root with a GET for the page region `#content-start`, and places the
  stock page that comes back: its region, title, `<body>` class, stock breadcrumbs and sidebar, and the stylesheets
  and scripts the document lacks, which load before the swap. Save, Save and continue editing, Save and add another,
  Save as new, a confirmed delete, row links, Add, breadcrumbs and the sidebar need no page load.
- Back and Forward (D7, reversed) fetch the page again as a page move and restore the scroll position.
- Changelist controls (D2): in a document with the page region, filter, search, sort, paging, date hierarchy, actions
  and list_editable saves get the stock page and place its region. The heading, the title and the object tools follow:
  the Add link carries the current filters.
- The server gives a content answer only to a request with `HX-Target: content-main` (D3), and responses vary on
  `HX-Target`. Note: send `HX-Target: content-main` from your own htmx calls to a changelist, not `HX-Request` alone,
  because a request with any other target now gets the stock page.
- A page that cannot be placed replaces the document from the same request (D8, D12): a page without the script
  (the index, an admin without the mixin, `htmx_enabled = False`, the login page), a page without `#content-start`,
  a 404, a 500. A document without `#content-start` behaves as in 0.1.0a1.
- `htmx_page_moves = False` on an admin keeps page loads for its pages and content answers for its changelist. The
  script tag carries `data-admin-root`, and `data-page-moves="off"` for that switch.
- Errors answers: the answer starts with the stock error note in `#errors-__note__`. A slot the script creates for a
  field without a `.form-row` or `td` goes after the field, where 0.1.0a1 put it inside the field. A filled slot opens
  its collapsed fieldset, and `admin-htmx:errors-placed` fires for themes that hide parts of a form. Errors a page
  load printed are removed by the next errors answer.
- Stock widgets after a page move: `filter_horizontal`, inline formsets, related-object links and the sidebar filter
  are initialised again, each one guarded. select2 loaded by a move attaches to `django.jQuery`.
- Theme contract: C3 gains `errors-__note__`, C4 covers `#content-start`, new C8 (the page region), C9 (chrome
  outside the region), C10 (`admin-htmx:errors-placed`) and C11 (CSS scoped by the `<body>` class).
- The Delete and History links open the dialog without their class in a document with the page region.
- Development: the `dev` group pins `django-jazzy-tabler==0.4.1`; its title and heading misses are fixed there.

## 0.1.0a1 (2026-12-13)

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
