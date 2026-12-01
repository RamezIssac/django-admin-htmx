"""Create the demo database: migrations, the sample data and the superuser admin / admin."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "examples.demo.settings")

import django

django.setup()

from django.contrib.auth import get_user_model
from django.core.management import call_command

from tests.testapp.models import Client
from tests.testapp.seed import seed

call_command("migrate", verbosity=0)
if not Client.objects.exists():
    seed()
if not get_user_model().objects.filter(username="admin").exists():
    get_user_model().objects.create_superuser("admin", "admin@example.com", "admin")
print(f"demo database ready: {django.conf.settings.DATABASES['default']['NAME']}, login admin / admin")
