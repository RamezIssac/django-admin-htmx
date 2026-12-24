# django-admin-htmx

Real htmx answers for the Django admin: page regions for page moves and changelists, dialogs and form errors.

The stock `ModelAdmin` views keep answering every request. For an htmx request, the server answers with the page or
with the part of it that changed, from the active theme's own templates, and the script places it without a page load.

## Status

Alpha (`0.3.0a1` on PyPI). Changelist work (filter, search, sort, paging, date hierarchy, actions, list_editable
save) happens without a page load. Delete confirmations, action pages such as `delete_selected` and the object history
open in a dialog. An invalid add or change form, and the user password form, answer with their errors only, placed at
their fields; the form keeps what was typed, added inline rows, selected files and widget state.
With `htmx_live_validation = True` the server checks a field of the add or change form when it changes, and its error
shows or clears at the field. Nothing is saved by a check.

Moves between the pages of admins with the mixin happen without a page load too: row links, Add, breadcrumbs, the
sidebar, Save, Save and continue editing, Save and add another, Save as new, a confirmed delete, Back and Forward,
and the user password page of a `UserAdmin` with the mixin.
The script fetches the stock page and places its page region `#content-start`, at the top or at the element the
address's fragment names. Back and Forward fetch the page again and restore the scroll position. A page it cannot
place (the index, an admin without the mixin, the login page, an error page) replaces the document from the same
request.

The request of a click on a link leaves when the mouse button goes down, and the click takes its answer
(`htmx_preload`, [Preload](#preload)).

## Requirements

- Python 3.11 to 3.13
- Django 5.2 or 6.1
- [django-htmx](https://pypi.org/project/django-htmx/) 1.29 or later (middleware and the htmx 2 script)
- [django-render-block](https://pypi.org/project/django-render-block/) 0.12 or later (renders named template blocks)

## Installation

```bash
pip install django-admin-htmx==0.3.0a1
```

Note: pin the version or pass `--pre`, because pip skips alpha releases by default.

Live validation needs [django-admin-api-mcp](https://pypi.org/project/django-admin-api-mcp/) 0.2 or later, the
`validation` extra:

```bash
pip install "django-admin-htmx[validation]==0.3.0a1"
```

## Usage

```python
# settings.py
INSTALLED_APPS = [..., "django_htmx", "admin_htmx"]
MIDDLEWARE = [..., "django_htmx.middleware.HtmxMiddleware"]
ADMIN_HTMX = {"HTMX_SCRIPT": "django_htmx/htmx-2.min.js"}  # optional; None when the admin pages load htmx 2 already

# admin.py
from admin_htmx import HtmxAdminMixin


class SalesAdmin(HtmxAdminMixin, admin.ModelAdmin):
    htmx_native_actions = ["export_csv"]  # actions that return a file
    htmx_live_validation = True  # check a field when it changes; needs django-admin-htmx[validation]
    htmx_preload = "hover"  # send a link's request after a rest of the pointer; "press" is the default
```

| Name | Default | Meaning |
|---|---|---|
| `htmx_enabled` | `True` | `False`: no script and stock responses |
| `htmx_native_actions` | `()` | action names submitted as a normal page request (actions that return a file) |
| `htmx_page_moves` | `True` | `False`: this admin's pages take no part in page moves. Links and saves on them are page loads, a move to one replaces the document, and its changelist gets content answers as in 0.1.0a1 |
| `htmx_live_validation` | `False` | `True`: a changed field of the add or change form is validated by the server and shows its own errors. Needs the `validation` extra. No setting to add: `admin_api_mcp` stays out of `INSTALLED_APPS` |
| `htmx_preload` | `"press"` | when the GET of a link leaves. `"press"`: when the mouse button goes down, before the click. `"hover"`: also after a rest of 65 ms of the pointer on the link. `"off"`: with the click |
| `ADMIN_HTMX["HTMX_SCRIPT"]` | `"django_htmx/htmx-2.min.js"` | static path of htmx 2; `None` when the admin pages load it themselves |
| `data-admin-htmx="off"` | | on a link, a form or an ancestor: a normal page request, and no preload. On a field or an ancestor: no live validation starts from it |
| `data-admin-htmx="dialog"` | | on a link or an ancestor: the answer opens in the dialog |

Note: list file-returning actions in `htmx_native_actions`, not left to the default, because an XHR response cannot
become a browser download.

Note: set `htmx_page_moves = False` on an admin whose form has a widget that binds only at page load, not
`htmx_enabled = False`, because the errors answers and dialogs then stay.

### Preload

A click is a press and a release, about 80 ms apart. The script sends the GET of a link at the press, and the click
takes the answer that is on its way: one request per click. Measured in Chromium on the test app, a list of 100 rows,
ms from the click to the usable page on a local connection / on one with a 150 ms round trip:

| Theme, click | `"off"` | `"press"` (default) | `"hover"` |
|---|---|---|---|
| stock, sort a column | 73 / 281 | 42 / 197 | 42 / 42 |
| stock, row link (list to form) | 60 / 260 | 36 / 179 | 36 / 35 |
| stock, breadcrumb (form to list) | 57 / 265 | 31 / 184 | 29 / 29 |
| django-jazzy-tabler, sort a column | 101 / 319 | 70 / 242 | 75 / 69 |
| django-jazzy-tabler, row link (list to form) | 69 / 278 | 44 / 194 | 43 / 42 |
| django-jazzy-tabler, breadcrumb (form to list) | 97 / 315 | 66 / 230 | 66 / 65 |

- `htmx_preload = "hover"` on an admin also sends the request after the pointer has rested 65 ms on a link. A rest
  that no click follows costs the server one page render. A pointer that leaves before the answer aborts the request,
  and the browser's data saver switches the rest off.
- The click takes an answer that is at most 5 seconds old. A save, an action, a move to another page and Back drop it.
- Dialogs, redirects, the login page and error pages come out as without preload.
- Touch: a tap sends its request with the click, a finger that scrolls sends none.
- Messages: a preload shows and consumes no message. When one waits, the admin answers the preload with 204 and the
  click sends its own request, which shows the message. A page outside the mixin (the index, an admin without the
  mixin) shows a waiting message in its answer to a preload: a press that no click follows loses it.

Note: mark a GET link of your own that changes data with `data-admin-htmx="off"`, not left as a plain link, because
its request leaves at the press, and with `htmx_preload = "hover"` at a rest of the pointer, before any click.

### Live validation

A check posts the form to its own URL with `_validate=<field name>`. The server validates the whole form inside a
transaction it rolls back and answers with the errors of the named field: about 150 bytes and 3 ms on the test app,
against 35 KB and 20 ms for the page of the invalid form. The user needs the permission the Save needs. A check sends
no file and no value of a password input, and the user password page takes no check. Non-field errors and the errors
of fields the user has not changed come with the Save.

Note: guard a `clean()` or a `validate_changeform()` that sends mail, calls another service or adds a message with
`getattr(request, "is_dry_run", False)`, not left as it is, because a check runs the form's validation on every
changed field.

`request.is_dry_run` is `True` while a check validates. The database writes of a check are rolled back. A form has
the request only when the admin passes it in, for example from `get_form()`.

How it works: [docs/DESIGN.md](docs/DESIGN.md). What a theme provides: [docs/theme-contract.md](docs/theme-contract.md).
The stock admin needs nothing more. [django-jazzy-tabler](https://pypi.org/project/django-jazzy-tabler/) prints the
page region from 0.4.2; on 0.4.1 moves between pages stay page loads, as with 0.1.0a1.
Try it: [examples/demo](examples/demo/README.md).

| Check | Fires when |
|---|---|
| `admin_htmx.E001` | `django_htmx.middleware.HtmxMiddleware` is missing from `MIDDLEWARE` |
| `admin_htmx.E002` | `ADMIN_HTMX["HTMX_SCRIPT"]` points into `django_htmx` and `django_htmx` is missing from `INSTALLED_APPS` |
| `admin_htmx.E003` | an admin sets `htmx_live_validation = True` and `admin_api_mcp.writes.dry_run_changeform` does not import (django-admin-api-mcp 0.2 or later is missing) |
| `admin_htmx.E004` | an admin sets `htmx_preload` to a value other than `"press"`, `"hover"` and `"off"` |

## Development

```bash
uv sync
uv run pytest                    # tests/browser skips without the browser group
uvx nox                          # lint, the Django x Python matrix and the browser tests
uvx nox -s "tests(django=6.1)"
uvx nox -s tests_browser
uvx nox -s tests_browser_jazzy               # the browser tests on django-jazzy-tabler, outside the defaults
uv run python scripts/measure_fragments.py   # each answer against its full page
```

## License

MIT
