# django-admin-htmx: design

The stock `ModelAdmin` views answer every request. For an htmx request, `HtmxAdminMixin` keeps the stock page or
turns it into a smaller answer rendered from the same template and context. One script on the page decides which
clicks and submits become htmx requests; the server decides what each one gets back. The script places a stock page
that comes back by htmx in the page region `#content-start`: moves between admin pages need no page load. The
request of a click on a link leaves when the mouse button goes down (S19).

## Answers

| Answer | Body | Headers | Used for |
|---|---|---|---|
| page | the stock page, unchanged | no `X-Admin-Htmx` | a request for `#content-start`: a move to another admin page, a changelist control (filter, search, sort, page, date hierarchy, facets, action result, list_editable save), an invalid save as new |
| content | `<title>{title block}</title><div id="admin-htmx-messages" hx-swap-oob="innerHTML">{messages block}</div>{content block}` | `X-Admin-Htmx: content` | the same changelist controls when the request is for `#content-main`: a document without the page region, `htmx_page_moves = False` |
| dialog | the messages slot, then `<div id="admin-htmx-dialog-content" data-title="{context title}">{content block}</div>` | `X-Admin-Htmx: dialog`, `HX-Retarget: #admin-htmx-dialog-body`, `HX-Reselect: #admin-htmx-dialog-content`, `HX-Reswap: innerHTML`, `HX-Push-Url: false` | delete confirmation, action pages (`delete_selected`), object history |
| errors | `<div id="errors-__note__" hx-swap-oob="innerHTML"><p class="errornote">{stock note}</p></div>`, then one `<div id="errors-{slot}" data-anchor="{element id}" hx-swap-oob="innerHTML">{ErrorList}</div>` per error, nothing else | `X-Admin-Htmx: errors`, `HX-Reswap: none`, `HX-Push-Url: false`, `HX-Trigger: {"admin-htmx:errors": {}}` | invalid add or change form, invalid user password form |
| errors of a check | one `<div id="errors-{slot}" data-anchor="{element id}" hx-swap-oob="innerHTML">{ErrorList}</div>` per field named in `_validate`, empty for a valid field, nothing else | `X-Admin-Htmx: errors`, `HX-Reswap: none`, `HX-Push-Url: false` | live validation: a POST of the add or change form that carries `_validate` |
| client redirect | empty | `HX-Redirect: <url>` | saved add or change form, deleted object, saved user password |

`admin_htmx/fragments.py` owns the answer shapes and headers.

Error slots: a field's slot is `form.add_prefix(name)` (`date`, `items-0-quantity`); the main form's non-field errors
use `__all__`, an inline row's `{prefix}-{i}-__all__`, a formset's own errors `{prefix}-__all__`. The error markup is
Django's `ErrorList` rendering, the same markup the theme prints. The bound forms come from the stock response's
context (`adminform.form`, `inline_admin_formsets[*].formset`; `form` on the user password page). `data-anchor`
names the element the error belongs next to: the field's widget (the first input of a field with several, such as a
split date and time), an inline row's first visible field, the inline group (`{prefix}-group`), or none for the main
form's non-field errors. The note is the stock "Please correct the error below." in its singular or plural.

## Server behaviour

`wants_fragment(request)`: `request.htmx` is truthy, it is not boosted (`HX-Boosted`), not a history restore
(`HX-History-Restore-Request`), and `_popup` is in neither `request.GET` nor `request.POST`. Any other request gets the
stock response.

A content answer goes only to a request whose `HX-Target` is `content-main`. A request with any other target keeps
the stock page: the script sends `content-start` and places the page's region (S16). Dialog, errors and client
redirect answers are the same for every target.

The content answer's `<title>` comes from the template's `title` block; htmx copies it into the page head. The page's
heading sits outside `#content-main` (theme contract C7) and stays in place across content answers.

| View | Stock response | htmx answer |
|---|---|---|
| `changelist_view` | `TemplateResponse` with `cl` in its context | content for `HX-Target: content-main`, else unchanged (page) |
| `changelist_view` | `TemplateResponse` without `cl` (an action's own page) | dialog |
| `changelist_view` | redirect whose path is empty or equals `request.path` | unchanged: the XHR follows it and gets the changelist's answer |
| `changeform_view` GET | `TemplateResponse` | content for `HX-Target: content-main`, else unchanged (page) |
| `changeform_view` POST | `TemplateResponse` with truthy `errors`, no `_saveasnew` in POST | errors |
| `changeform_view` POST | any other `TemplateResponse` (an invalid save-as-new turns the page into an add form) | unchanged |
| `changeform_view` | redirect | client redirect |
| `changeform_view` POST that carries `_validate` | not called | errors of a check; 400, 403 or 404 as below |
| `delete_view`, `history_view` | `TemplateResponse` | dialog |
| `delete_view` | redirect (the object is deleted) | client redirect |
| `user_change_password` (`UserAdmin`) | `TemplateResponse` | its template extended by `admin_htmx/page_with_media.html` (D13); then content for `HX-Target: content-main`, else unchanged (page) |
| `user_change_password` POST | `TemplateResponse` whose `form` has errors | errors |
| `user_change_password` POST that carries `_validate` | not called | 400 |
| `user_change_password` | redirect (the password is saved, or the form data conflicts) | client redirect |
| any of them | redirect not covered above | client redirect |
| any of them | anything else (rendered `HttpResponse`, file, error, template without a `content` block) | unchanged |

Every response of these views carries `Vary: HX-Request, HX-Target, HX-Preloaded`. A template without a `messages`
block answers with an empty messages slot. `htmx_enabled = False` returns the stock responses untouched and adds no
media.
`htmx_enabled = False` and `htmx_page_moves = False` keep the stock user password page, which prints no media.

## Preload requests

A request that carries `HX-Preloaded` is a preload: the script sends it when the mouse button goes down on a link,
before the click (S19). `fragments.respond` gives it the answer the same request gets without the header, with one
exception: a preload shows, stores and consumes no message.

| Preload request to a view of the mixin | Answer | Message storage |
|---|---|---|
| No message waits and the view adds none | as without the header | unchanged |
| A message waits: a request whose answer showed no page added it (an action that returns a file) | 204, empty, the response of the view is not rendered | unchanged: the next page shows the message |
| The view adds a message (the change form of a deleted object redirects with a warning) | 204, empty | unchanged: the message is not stored, and the request of the click adds it again |

After a 204 the click sends its own request. A page outside the mixin (the index, an admin without the mixin,
`htmx_enabled = False`) renders for a preload as for a click: its answer shows a message that waits, the click that
takes the answer shows it, and a press or a rest without a click loses it.

## Live validation

`htmx_live_validation = True` on an admin, with the `validation` extra installed (check `admin_htmx.E003`). A POST of
the add or change form that carries `_validate` is a check. `HtmxAdminMixin.htmx_validate` answers it and the stock
view is not called, with or without `HX-Request`:

| Step | Result |
|---|---|
| CSRF token (`csrf_protect`, with or without the middleware) | 403 when missing or wrong |
| `htmx_live_validation` and `htmx_enabled` | 400 when either is off |
| The save's permission: `has_add_permission`, or `get_object` and `has_change_permission` on it | 403 |
| The object of a change form | 404 when it does not exist |
| `admin_api_mcp.writes.dry_run_changeform(model_admin, request, obj, change)` | the bound form and formsets |

The dry run calls the admin's own `validate_changeform(request, obj, change)` when it defines one, else it validates
the form and the inline formsets as the stock view does. It runs inside a transaction that is rolled back.
`request.is_dry_run` is `True` during the run and `False` after it. `save_model`, the log entry and the success
message are not reached.

The whole form is validated. The answer holds one element per field that owns an input named in `_validate`: the
field's `ErrorList`, empty for a valid field. A field with several inputs answers to each of their names
(`when_0`, `when_1`). A name no field owns gets no element. Non-field errors, the errors of other fields, the note
and `HX-Trigger` are left to the answer of a Save.

The user password page takes no check: the script starts none there (S18), and a POST of `user_change_password` that
carries `_validate` answers 400 and saves nothing.

## Client behaviour (`admin_htmx/static/admin_htmx/admin_htmx.js`)

The script reads its options from its own tag, and again from the tag of each page it places:
`data-native-actions` (comma-separated action names), `data-admin-root` (the URL of the admin index),
`data-page-moves="off"` (printed for `htmx_page_moves = False`), `data-live-validation="on"` (printed for
`htmx_live_validation = True`) and `data-preload` (`"hover"` or `"off"`, printed for `htmx_preload`; press
without it).

The page region is `#content-start` (theme contract C8). The document has it when the element exists and the options
carry no `data-page-moves="off"`.

| Id | Rule |
|---|---|
| S1 | Does nothing when `window.htmx` is missing, or when the URL has `_popup` |
| S2 | htmx config: `historyCacheSize = 0`, `refreshOnHistoryMiss = true`, `includeIndicatorStyles = false`, `allowEval = false`; on `body`, `hx-sync="this:replace"` (the last request wins) and `hx-history="false"` (no page snapshot) |
| S3 | Creates the messages slot when the theme has none (theme contract C2), at page load and after each placed page, and `<dialog id="admin-htmx-dialog">` with a close button and `#admin-htmx-dialog-body`. Closing the dialog empties its body |
| S4 | Every request: `htmx.ajax(verb, url, {source, values, target, select: target, swap: "outerHTML"})`. The target is `#content-start` in a document with the page region, else `#content-main`. htmx gets no history option: the script keeps the history (S17) |
| S5 | `click` on `a[href]`. A request of the page: the link is inside `#content-main` or the dialog and its URL has the page's origin and path, or it is a dialog link (S6). A page move (S15): any other link under the admin root, in a document with the page region. Ignored when the default is prevented, a modifier key or another button is used, the link has `target` or `download`, its `href` starts with `#`, or it or an ancestor has `data-admin-htmx="off"` |
| S6 | Dialog links: `data-admin-htmx="dialog"` on the link or an ancestor, and the stock `a.deletelink` and `a.historylink` (the change form's Delete and History links). In a document with the page region any link to `delete_view` or `history_view` opens the dialog: it is a page move the server answers with a dialog |
| S7 | `submit` of a form inside `#content-main` or the dialog whose `action` attribute resolves to the page's URL. GET drops the URL's query (the form's fields replace it). The submitter's `name` and `value` are sent |
| S8 | A changelist submit with the `index` (Run) button whose action is in `data-native-actions` is left to the browser |
| S9 | `.cancel-link` inside the dialog closes it |
| S10 | After a swap into the dialog body: the response URL becomes the dialog's page, against which links and form actions inside the dialog resolve (S5, S7); the dialog gets `aria-label` from `data-title`, and `showModal()` opens it |
| S11 | After a swap of `#content-main` or `#content-start`: close the dialog, S3, S12. Scroll: a page move starts at the top, or at the element its address's fragment names, Back and Forward at the entry's saved position, a request of the page itself keeps its place and scrolls `#content-main` into view when its top is above the viewport. Each of these scrolls is instant (`behavior: "instant"`), as at a page load, also under a theme's `scroll-behavior: smooth` |
| S12 | Re-runs the stock initialisers the swapped region needs: `window.Actions` for row selection, `admin/js/filters.js` for the filters' collapse state, `DateTimeShortcuts.init()` for date and time fields, `djangoAdminSelect2()` for autocomplete fields without select2. For a placed page also `initSidebarQuickFilter()`, `SelectFilter.init()` for each `filter_horizontal` select, the inline formsets without an add-row link, and the `change` trigger of the related-object selects. Each initialiser runs guarded: an error is logged and the next one runs. The document and window listeners they add, and the calendar and clock boxes, last until the next swap |
| S13 | On `admin-htmx:errors`: empty every `[id^="errors-"]` slot, and remove from `#content-main` each `ul.errorlist`, `p.errornote` and `errors` class left by a page load or an earlier answer. Before htmx places the answer (`htmx:beforeSwap`): create each slot the page lacks (theme contract C3), first in the anchor's `.form-row` or `td`, else after the anchor when it is an `input`, `select` or `textarea`, else in the anchor, else after `#errors-__note__`, else at the top of the form; htmx then fills every slot and logs no missing target. Before the swap the script also removes `#id_{name}_error`, the field's list as a page load printed it. After the answer: remove `errors` from each element of `#content-main` that shows no error any more, add `errors` to each filled slot's `.form-row` or `td`, open each closed `<details>` around a filled slot, trigger `admin-htmx:errors-placed` on `#content-main` with `detail.slots` (theme contract C10), scroll the first filled slot after the note to the centre |
| S14 | An answer without `X-Admin-Htmx` to a request of the script is a page or a file, and htmx logs nothing for it. A page that can be placed is placed (S16): an HTML body, a status under 400, a document with the page region, and in the fetched page `#content-start` and the script tag without `data-page-moves="off"`. Any other HTML body replaces the document from the same response (`document.write`) in its own history entry (the entry of a Back move is reused), when the request is not a GET or the response URL is under the admin root. A GET with any other body navigates to the response URL. Any other body shows a notice naming `htmx_native_actions` |
| S15 | A page move is an htmx GET for `#content-start`. It starts from a link (S5), from the `HX-Redirect` of an answer whose URL is under the admin root (followed in `htmx:beforeOnLoad`), or from Back and Forward (S17). A move the XHR cannot finish (`htmx:sendError`) navigates to the URL. Without the page region none starts: a link is left to the browser, `HX-Redirect` to htmx, and Back reloads (S17) |
| S16 | Placing a page. First the stylesheets and scripts the fetched page has outside its region and the document lacks are loaded, in the page's order. A script printed before `admin/js/jquery.init.js` loads with `django.jQuery` as `window.jQuery` and `window.$`, which get their values back after it. The script waits for them, 3 seconds at most, then one task for their ready handlers. A later request cancels the placement. Then: the history entry (S17), the options of the page's script tag, the `<body>` class, the stock breadcrumbs (`#container > nav` holding `.breadcrumbs`), and `htmx.swap` of `#content-start` with `#nav-sidebar` out of band. htmx takes the `<title>` and runs the scripts inside the region |
| S17 | History. The script pushes one entry per address shown and none when the address stays (an action, Save and continue editing). Each entry keeps its scroll position in memory. On `popstate` to another address: a page move that replaces the entry when the server redirects it, or `location.reload()` without the page region |
| S18 | Live validation, with `data-live-validation="on"`. A check starts from a named field of a form inside `#content-main` whose method is POST and whose `action` resolves to the page's URL, with a path that ends in `/add/` or `/change/`. It starts on a `change` event, on `select2:select` and `select2:unselect` of `window.jQuery` and `django.jQuery`, and on `focusout` of an input or textarea whose value differs from the one last sent (the stock calendar and clock fill the input without an event). No check starts from a file input, a password input, a field inside `.selector` (a `filter_horizontal` box), a name that holds `__prefix__`, or a field with `data-admin-htmx="off"` on it or on an ancestor. The request is an htmx POST to the form's URL from `<span id="admin-htmx-check" hx-sync="this:queue last">`: the form's fields as a submit sends them, without file entries and without the values of password inputs, with every option of each `.selector-chosen select`, and `_validate` once per field changed since the last answered check. A check waits for the check in flight, and the last one waiting carries the fields of those it replaced. No check starts while another request runs (an element with `htmx-request` other than the span). The answer of a check sent before a later request of another kind is dropped. S13 places the answer, without the scroll and without `admin-htmx:errors-placed`; when no error is left in `#content-main`, the note (`p.errornote`) is removed |
| S19 | Preload. The GET that a click on a link sends (S5: a request of the page, a dialog link, a page move) leaves before the click, as an XHR of the script with the headers of the click's request (`HX-Request`, `HX-Target`, `HX-Current-URL`) and `HX-Preloaded: true`. Press: on `mousedown` with the primary button and no modifier key, unless the options carry `data-preload="off"`. Hover, with `data-preload="hover"`: also 65 ms after `pointerover` of a mouse on the link, unless `navigator.connection.saveData` is set. No preload starts in a document without the page region, for the admin's `logout/`, while a request other than a check runs, or while the preload of the same URL is younger than 5 seconds. One preload exists at a time. It is aborted when the pointer leaves the link before the answer, when a preload of another URL starts, and when any request of the script other than a check starts: a save, an action, a move, Back. A click on the link within 5 seconds of the preload's start takes it: in `htmx:beforeRequest` the script replaces `send` and `abort` of the click's XHR, and when the preload has ended it gives that XHR the preload's `status`, `response`, `responseText`, `responseURL` and response headers and calls its `onload`. htmx handles the answer as the answer of the click: a page, a dialog, `HX-Redirect`, a file, a login or error page (S14, S15). The busy look starts at the click. A preload that ended with 204 or without an answer is not taken: the click's XHR is sent. Touch: a tap fires `mousedown` together with its click, a finger that scrolls fires none, and the `pointerover` of a finger is ignored. Enter on a link sends the click's request without a preload |

The stylesheet (`admin_htmx/static/admin_htmx/admin_htmx.css`) dims `#content-main` while a request from inside it is
in flight and `#content-start` during a page move (`body.htmx-request`), and sizes the dialog to `min(48rem, 92vw)`
over a backdrop. It sets no theme colours: the dialog inherits
the page's text and background colours.

## Preload, measured

The Chromium of Playwright 1.66, headless, against gunicorn (1 worker, 8 threads) with the test app and 100 sales,
on one machine, 2026-12-23. The slowed connection is a proxy that adds a round trip of 150 ms and limits the download
to 1,600 kbit/s. The gesture: the pointer rests 300 ms on the link, the button stays down 80 ms. Each cell is the
median of 15 runs after one warm-up run, in ms from the click to the first frame painted with the placed page, local
/ slowed.

| Theme, click | `"off"` | `"press"` (default) | `"hover"` |
|---|---|---|---|
| stock, sort a column | 73 / 281 | 42 / 197 | 42 / 42 |
| stock, row link (list to form) | 60 / 260 | 36 / 179 | 36 / 35 |
| stock, breadcrumb (form to list) | 57 / 265 | 31 / 184 | 29 / 29 |
| django-jazzy-tabler, sort a column | 101 / 319 | 70 / 242 | 75 / 69 |
| django-jazzy-tabler, row link (list to form) | 69 / 278 | 44 / 194 | 43 / 42 |
| django-jazzy-tabler, breadcrumb (form to list) | 97 / 315 | 66 / 230 | 66 / 65 |

Every cell sent 1 request per click. Server time and bytes per click are the same in the three columns (sorting on
the stock theme: 28 to 30 ms, 8.9 KB on the wire).

Touch, emulated Pixel 7, stock theme. The second script is the package's script with a preload added on `touchstart`.

| Script | 20 scrolls that start on a row link | Tap on a sort link: ms from the release to the usable page, local / slowed | Tap on a row link |
|---|---|---|---|
| the package's script | 0 requests | 76 / 284 | 70 / 269 |
| with a preload on `touchstart` | 20 requests | 56 / 192 | 53 / 170 |

Two findings of the same measurement, with no code in the package: a page load fetches `/admin/jsi18n/` on every page
(150 ms on the slowed connection), a project can serve it with a cache header, and page moves skip it. On a large
table `date_hierarchy` can be the slowest query of a changelist (81 of 109 ms on a list of 100,000 sales, SQLite).

## Decisions

| Id | Decision | Rejected |
|---|---|---|
| D1 | The stock `ModelAdmin` views answer every request. For an htmx request the mixin renders named blocks of the response's own template with its own context (django-render-block) | Templates fed by a JSON API; copies of the theme's templates |
| D2 | One region per document. With the page region it is `#content-start`, filled from the stock page: the heading, the title and the object tools follow every answer. Without it, the `content` block is swapped into `#content-main` and the `messages` block travels out of band into `#admin-htmx-messages` | Sub-regions per interaction (`result_list`, `filters`): block names differ per theme, and the management form, CSRF token and error note sit outside them. A second out-of-band slot for the object tools: the block has another name in each theme |
| D3 | The server picks the answer (page, content, dialog, errors, client redirect) and steers the swap with response headers: a dialog answer retargets itself with `HX-Retarget`, `HX-Reselect` and `HX-Reswap`. The script sends every request of a document with the same target and select, and the server reads `HX-Target`: a content answer goes only to `content-main` | A request header of the package's own; region names per interaction sent by the client |
| D4 | The script uses two document-level listeners (`click`, `submit`) that call `htmx.ajax`. No `hx-*` attributes in templates and no `hx-boost` | `hx-boost`: its form listener runs before listeners registered at window `load`, which fill the form on submit (`filter_horizontal`) |
| D5 | An invalid add or change form is answered with its errors only. The form on the page is not re-rendered | Re-rendering the form region: every widget script (date shortcuts, select2, SelectFilter2, inlines.js, editors) would need re-initialising, and a selected file would be lost |
| D6 | Moves between admin pages travel by htmx. A saved form and a deleted object answer with `HX-Redirect`; the script follows it, and every link under the admin root, with a GET for the page region and places the stock page (S15, S16). On by default; `htmx_page_moves = False` on an admin and a document without the page region keep page loads | A page load per move (0.1.0a1). `hx-boost` on `<body>`: every script at the end of the body runs again on each move |
| D7 | htmx history cache is off. Back and Forward fetch the page of the entry again as a page move and restore its scroll position; without the page region they reload | DOM snapshots of admin pages in `localStorage` |
| D8 | Every fragment carries `X-Admin-Htmx`. An answer without it is a page or a file: its page region is placed or the document is replaced, from the one response (S14) | Sniffing the body for `<html` |
| D9 | Actions that return a file are listed in `htmx_native_actions` and submit as a normal page request | Reading the XHR as a blob and saving it: depends on htmx internals |
| D10 | htmx 2, the file django-htmx ships (`django_htmx/htmx-2.min.js`). All htmx calls live in the one script | htmx 4: not verified |
| D11 | Themes conform to the stock ids (`#content-main`, `#content-start`). The package holds no per-theme selector map | A settings map of selectors per theme: the theme's DOM would be described in two places |
| D12 | A page that cannot be placed replaces the document: a page without the script (the index, an admin without the mixin, `htmx_enabled = False`, the login page), a page without `#content-start`, `htmx_page_moves = False`, a 404, a 500 | The script on every admin page through a theme include: an admin without the mixin would get page answers it did not ask for |
| D13 | The user password page prints the admin's media through `admin_htmx/page_with_media.html`, which extends the page's own template (the theme's, or `change_user_password_template`) and adds the media to `extrahead`, with the CSP nonce on Django 6.0 and later | A copy of the password template per theme; the script on every admin page through a theme include (D12) |
| D14 | Live validation is off by default (`htmx_live_validation`) and runs `admin_api_mcp.writes.dry_run_changeform` of django-admin-api-mcp, an optional dependency (`django-admin-htmx[validation]`, check E003) | A hard dependency: every install would bring the MCP SDK for one function. A copy of the dry run in this package: the pipeline would have two owners. The stock view inside a rolled-back transaction: `save_model`, the log entry and the message run on every check |
| D15 | A POST that carries `_validate` saves nothing in any configuration: the mixin answers it before the stock view, with 400 when live validation or htmx is off | The stock view for an admin with the switch off: it saves a valid form |
| D16 | A check validates the whole form and answers with the errors of the named fields only. Non-field errors, the errors of fields the user has not changed and the note come with a Save; the note goes when a check clears the last error on the page | The note and every error in each answer: an add form would fill with errors of fields the user has not reached |
| D17 | A check sends no file and no value of a password input, and none starts from them. The server validates the form without them. The user password page takes no check | Passwords in every check: a typed or autofilled secret would leave the browser on each field change, before the user submits, and password validators would run each time |
| D18 | Checks are not aborted. They queue on their own source element, the last one waiting carries the fields of the ones it replaced, none starts while another request runs, and the answer of a check that a Save or a move overtook is dropped | `hx-sync` replace, as for the other requests: htmx logs each aborted request as an error, and a Save right after a change would abort a check every time. A change dropped while a check runs: the field would keep the older answer |
| D19 | Preload lives in the package's script: an XHR of its own at the press, whose answer the XHR of the click takes before htmx reads it (S19). htmx sees one request, and every answer goes the way it goes without preload | The htmx preload extension: it relies on the browser's HTTP cache, admin pages answer `no-store`, and the click asked again (2 requests, measured). Speculation rules: page loads only, Chromium only. Code of the script's own that places a preloaded page: a dialog answer and a redirect were asked twice in the prototype |
| D20 | `htmx_preload` is `"press"` by default, `"hover"` per admin, `"off"` to switch it off (check E004 for any other value). A press sends the one request its click needs. Touch gets no preload of its own | Hover by default: a page render for every rest that no click follows. A preload on `touchstart`: 20 scrolls that start on a row link sent 20 requests, for 20 ms (local) and 92 ms (slowed) less on a tap |
| D21 | A preload shows, stores and consumes no message: the mixin answers 204 when one waits or the view added one, and the click asks again | Rendering for a preload as for a click: a message that waits would be consumed by a press or a rest that no click follows |

`docs/DECISIONS.md` names the test that enforces each decision. `docs/theme-contract.md` lists what a theme provides.
