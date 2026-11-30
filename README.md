# django-admin-htmx

Real htmx answers for the Django admin: fragments for changelists, dialogs and form errors.

The stock `ModelAdmin` views keep answering every request. For an htmx request, the server renders only the part of
the page that changed, from the active theme's own templates.

## Status

Alpha (`0.1.0a1`, unreleased). The package skeleton and its system checks are in place; the fragments arrive in the
following releases.

## Requirements

- Python 3.11 to 3.13
- Django 5.2 or 6.1
- [django-htmx](https://pypi.org/project/django-htmx/) 1.29 or later (middleware and the htmx 2 script)
- [django-render-block](https://pypi.org/project/django-render-block/) 0.12 or later (renders named template blocks)

## Settings

```python
INSTALLED_APPS = [..., "django_htmx", "admin_htmx"]
MIDDLEWARE = [..., "django_htmx.middleware.HtmxMiddleware"]
```

| Check | Fires when |
|---|---|
| `admin_htmx.E001` | `django_htmx.middleware.HtmxMiddleware` is missing from `MIDDLEWARE` |
| `admin_htmx.E002` | `ADMIN_HTMX["HTMX_SCRIPT"]` points into `django_htmx` and `django_htmx` is missing from `INSTALLED_APPS` |

## Development

```bash
uv sync
uv run pytest
uvx nox                          # lint and the Django x Python matrix
uvx nox -s "tests(django=6.1)"
```

## License

MIT
