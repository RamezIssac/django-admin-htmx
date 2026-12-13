# django-admin-htmx

Real htmx answers for the Django admin: fragments for changelists, dialogs and form errors.

The stock `ModelAdmin` views keep answering every request. For an htmx request, the server renders only the part of
the page that changed, from the active theme's own templates.

## Status

Alpha (`0.1.0a1`). Changelist work (filter, search, sort, paging, date hierarchy, actions, list_editable
save) happens without a page load. Delete confirmations, action pages such as `delete_selected` and the object history
open in a dialog. An invalid add or change form answers with its errors only, placed at their fields; the form keeps
what was typed, added inline rows, selected files and widget state.

## Requirements

- Python 3.11 to 3.13
- Django 5.2 or 6.1
- [django-htmx](https://pypi.org/project/django-htmx/) 1.29 or later (middleware and the htmx 2 script)
- [django-render-block](https://pypi.org/project/django-render-block/) 0.12 or later (renders named template blocks)

## Installation

```bash
pip install django-admin-htmx==0.1.0a1
```

Note: pin the version or pass `--pre`, because pip skips alpha releases by default.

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
```

| Name | Default | Meaning |
|---|---|---|
| `htmx_enabled` | `True` | `False`: no script and stock responses |
| `htmx_native_actions` | `()` | action names submitted as a normal page request (actions that return a file) |
| `ADMIN_HTMX["HTMX_SCRIPT"]` | `"django_htmx/htmx-2.min.js"` | static path of htmx 2; `None` when the admin pages load it themselves |
| `data-admin-htmx="off"` | | on a link, a form or an ancestor: a normal page request |
| `data-admin-htmx="dialog"` | | on a link or an ancestor: the answer opens in the dialog |

Note: list file-returning actions in `htmx_native_actions`, not left to the default, because an XHR response cannot
become a browser download.

How it works: [docs/DESIGN.md](docs/DESIGN.md). What a theme provides: [docs/theme-contract.md](docs/theme-contract.md).
Try it: [examples/demo](examples/demo/README.md).

| Check | Fires when |
|---|---|
| `admin_htmx.E001` | `django_htmx.middleware.HtmxMiddleware` is missing from `MIDDLEWARE` |
| `admin_htmx.E002` | `ADMIN_HTMX["HTMX_SCRIPT"]` points into `django_htmx` and `django_htmx` is missing from `INSTALLED_APPS` |

## Development

```bash
uv sync
uv run pytest                    # tests/browser skips without the browser group
uvx nox                          # lint, the Django x Python matrix and the browser tests
uvx nox -s "tests(django=6.1)"
uvx nox -s tests_browser
uv run python scripts/measure_fragments.py   # each answer against its full page
```

## License

MIT
