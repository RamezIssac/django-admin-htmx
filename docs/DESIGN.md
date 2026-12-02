# django-admin-htmx: design

The stock `ModelAdmin` views answer every request. For an htmx request, `HtmxAdminMixin` turns the stock response
into a smaller answer rendered from the same template and context. One script on the page decides which clicks and
submits become htmx requests; the server decides what each one gets back.

## Answers

| Answer | Body | Headers | Used for |
|---|---|---|---|
| content | `<title>{title block}</title><div id="admin-htmx-messages" hx-swap-oob="innerHTML">{messages block}</div>{content block}` | `X-Admin-Htmx: content` | changelist filter, search, sort, page, date hierarchy, facets, action result, list_editable save |
| dialog | the messages slot, then `<div id="admin-htmx-dialog-content" data-title="{context title}">{content block}</div>` | `X-Admin-Htmx: dialog`, `HX-Retarget: #admin-htmx-dialog-body`, `HX-Reselect: #admin-htmx-dialog-content`, `HX-Reswap: innerHTML`, `HX-Push-Url: false` | delete confirmation, action pages (`delete_selected`), object history |
| errors | one `<div id="errors-{slot}" data-anchor="{element id}" hx-swap-oob="innerHTML">{ErrorList}</div>` per error, nothing else | `X-Admin-Htmx: errors`, `HX-Reswap: none`, `HX-Push-Url: false`, `HX-Trigger: {"admin-htmx:errors": {}}` | invalid add or change form |
| client redirect | empty | `HX-Redirect: <url>` | saved add or change form, deleted object |

`admin_htmx/fragments.py` owns the answer shapes and headers.

Error slots: a field's slot is `form.add_prefix(name)` (`date`, `items-0-quantity`); the main form's non-field errors
use `__all__`, an inline row's `{prefix}-{i}-__all__`, a formset's own errors `{prefix}-__all__`. The error markup is
Django's `ErrorList` rendering, the same markup the theme prints. The bound forms come from the stock response's
context (`adminform.form`, `inline_admin_formsets[*].formset`). `data-anchor` names the element the error belongs
next to: the field's widget, an inline row's first visible field, the inline group (`{prefix}-group`), or none for
the main form's non-field errors.

## Server behaviour

`wants_fragment(request)`: `request.htmx` is truthy, it is not boosted (`HX-Boosted`), not a history restore
(`HX-History-Restore-Request`), and `_popup` is in neither `request.GET` nor `request.POST`. Any other request gets the
stock response.

The content answer's `<title>` comes from the template's `title` block; htmx copies it into the page head. The page's
heading sits outside `#content-main` (theme contract C7) and stays in place across content answers.

| View | Stock response | htmx answer |
|---|---|---|
| `changelist_view` | `TemplateResponse` with `cl` in its context | content |
| `changelist_view` | `TemplateResponse` without `cl` (an action's own page) | dialog |
| `changelist_view` | redirect whose path is empty or equals `request.path` | unchanged: the XHR follows it and gets a content answer |
| `changeform_view` GET | `TemplateResponse` | content |
| `changeform_view` POST | `TemplateResponse` with truthy `errors`, no `_saveasnew` in POST | errors |
| `changeform_view` POST | any other `TemplateResponse` (an invalid save-as-new turns the page into an add form) | unchanged |
| `changeform_view` | redirect | client redirect |
| `delete_view`, `history_view` | `TemplateResponse` | dialog |
| `delete_view` | redirect (the object is deleted) | client redirect |
| any of them | redirect not covered above | client redirect |
| any of them | anything else (rendered `HttpResponse`, file, error, template without a `content` block) | unchanged |

Every response of these views carries `Vary: HX-Request`. A template without a `messages` block answers with an empty
messages slot. `htmx_enabled = False` returns the stock responses untouched and adds no media.

## Client behaviour (`admin_htmx/static/admin_htmx/admin_htmx.js`)

The script reads its options from its own tag (`data-native-actions`, comma-separated action names).

| Id | Rule |
|---|---|
| S1 | Does nothing when `window.htmx` is missing, or when the URL has `_popup` |
| S2 | htmx config: `historyCacheSize = 0`, `refreshOnHistoryMiss = true`, `includeIndicatorStyles = false`, `allowEval = false`; on `body`, `hx-sync="this:replace"` (the last request wins) and `hx-history="false"` (no page snapshot) |
| S3 | Creates the messages slot when the theme has none (theme contract C2), and `<dialog id="admin-htmx-dialog">` with a close button and `#admin-htmx-dialog-body`. Closing the dialog empties its body |
| S4 | Every request: `htmx.ajax(verb, url, {source, values, target: "#content-main", select: "#content-main", swap: "outerHTML"})`, pushing the URL for GET and replacing it for other verbs |
| S5 | `click` on `a[href]` inside `#content-main` or the dialog whose URL has the page's origin and path, or on a dialog link (S6). Ignored when the default is prevented, a modifier key or another button is used, the link has `target` or `download`, its `href` starts with `#`, or it or an ancestor has `data-admin-htmx="off"` |
| S6 | Dialog links: `data-admin-htmx="dialog"` on the link or an ancestor, and the stock `a.deletelink` and `a.historylink` (the change form's Delete and History links) |
| S7 | `submit` of a form inside `#content-main` or the dialog whose `action` attribute resolves to the page's URL. GET drops the URL's query (the form's fields replace it). The submitter's `name` and `value` are sent |
| S8 | A changelist submit with the `index` (Run) button whose action is in `data-native-actions` is left to the browser |
| S9 | `.cancel-link` inside the dialog closes it |
| S10 | After a swap into the dialog body: the response URL becomes the dialog's page, against which links and form actions inside the dialog resolve (S5, S7); the dialog gets `aria-label` from `data-title`, and `showModal()` opens it |
| S11 | After a swap of `#content-main`: close the dialog, scroll the region into view when its top is above the viewport, then S12 |
| S12 | Re-runs the stock initialisers the swapped region needs: `window.Actions` for row selection, `admin/js/filters.js` for the filters' collapse state, `DateTimeShortcuts.init()` for date and time fields, `djangoAdminSelect2()` for autocomplete fields. The document and window listeners they add, and the calendar and clock boxes, last until the next swap |
| S13 | On `admin-htmx:errors`: empty every `[id^="errors-"]` slot and remove the `errors` class the script added. Before htmx places the answer (`htmx:beforeSwap`): create each slot the page lacks (theme contract C3), first in the anchor's `.form-row` or `td`, else in the anchor itself, else at the top of the form; htmx then fills every slot and logs no missing target. After the answer: add `errors` to each filled slot's `.form-row` or `td`, scroll the first filled slot to the centre |
| S14 | An answer without `X-Admin-Htmx` to a request of the script is not swapped, and htmx logs nothing for it: GET navigates to the response URL, another verb with an HTML body replaces the document in a new history entry (Back reloads the previous address, as after a native submit), any other body shows a notice naming `htmx_native_actions`. Applies to error statuses too |

The stylesheet (`admin_htmx/static/admin_htmx/admin_htmx.css`) dims `#content-main` while a request from inside it is
in flight, and sizes the dialog to `min(48rem, 92vw)` over a backdrop. It sets no theme colours: the dialog inherits
the page's text and background colours.

## Decisions

| Id | Decision | Rejected |
|---|---|---|
| D1 | The stock `ModelAdmin` views answer every request. For an htmx request the mixin renders named blocks of the response's own template with its own context (django-render-block) | Templates fed by a JSON API; copies of the theme's templates |
| D2 | One region: the `content` block, swapped into `#content-main`. The `messages` block travels out of band into `#admin-htmx-messages` | Sub-regions per interaction (`result_list`, `filters`): block names differ per theme, and the management form, CSRF token and error note sit outside them |
| D3 | The server picks the answer (content, dialog, client redirect) and steers the swap with response headers: a dialog answer retargets itself with `HX-Retarget`, `HX-Reselect` and `HX-Reswap`. The script sends every request with the same target and select | Region names sent by the client |
| D4 | The script uses two document-level listeners (`click`, `submit`) that call `htmx.ajax`. No `hx-*` attributes in templates and no `hx-boost` | `hx-boost`: its form listener runs before listeners registered at window `load`, which fill the form on submit (`filter_horizontal`) |
| D5 | An invalid add or change form is answered with its errors only. The form on the page is not re-rendered | Re-rendering the form region: every widget script (date shortcuts, select2, SelectFilter2, inlines.js, editors) would need re-initialising, and a selected file would be lost |
| D6 | A saved form and a deleted object answer with `HX-Redirect`: the next page is a normal page load | Navigation between pages without a page load |
| D7 | htmx history cache is off. Back and Forward reload the page | DOM snapshots of admin pages in `localStorage` |
| D8 | Every fragment carries `X-Admin-Htmx`. An answer without it is not swapped (S14) | Sniffing the body for `<html` |
| D9 | Actions that return a file are listed in `htmx_native_actions` and submit as a normal page request | Reading the XHR as a blob and saving it: depends on htmx internals |
| D10 | htmx 2, the file django-htmx ships (`django_htmx/htmx-2.min.js`). All htmx calls live in the one script | htmx 4: not verified |
| D11 | Themes conform to the stock ids (`#content-main`). The package holds no per-theme selector map | A settings map of selectors per theme: the theme's DOM would be described in two places |

`docs/DECISIONS.md` names the test that enforces each decision. `docs/theme-contract.md` lists what a theme provides.
