"""Demo settings: the test app on a file database, served with runserver."""

from pathlib import Path

from tests.settings import *

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": Path(__file__).with_name("demo.sqlite3")}}
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
MEDIA_ROOT = Path(__file__).with_name("media")
