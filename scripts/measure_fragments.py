"""Measure each htmx answer against the full page it replaces, on the test app and the active settings module.

    uv run python scripts/measure_fragments.py
    DJANGO_SETTINGS_MODULE=tests.settings uv run python scripts/measure_fragments.py

Method: Django test client logged in as a superuser, in-memory database seeded by ``tests.testapp.seed``,
1 warm-up and 30 timed runs per request, the median, the body size, its gzip size and the query count.
"""

import gzip
import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.settings")

import django

django.setup()

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext, setup_test_environment

from tests.testapp.seed import action, sales_form, seed

RUNS = 30
HX = {"HX-Request": "true", "HX-Target": "content-main"}  # the content answer; any other target gets the page


def measure(request, headers):
    """``(status, bytes, gzip bytes, queries, median ms)`` of ``request(headers)``: 1 warm-up and RUNS timed runs."""
    request(headers)
    times = []
    for _ in range(RUNS):
        start = time.perf_counter()
        request(headers)
        times.append((time.perf_counter() - start) * 1000)
    with CaptureQueriesContext(connection) as queries:
        response = request(headers)
    body = response.content
    return response.status_code, len(body), len(gzip.compress(body)), len(queries), statistics.median(times)


def interactions(client):
    """``(label, request)`` pairs; each request takes the extra headers and returns a response."""
    sales = "/admin/testapp/sales/"
    selected = action("delete_selected", 1, 2, 3)
    invalid = sales_form(1, ("A", -5, 1), slug="bad", date="no")
    live = "/live/testapp/sales/1/change/"  # the admin site with live validation switched on
    check = {**invalid, "_validate": "date"}
    return [
        ("Changelist (q=S, 100 rows)", lambda headers: client.get(f"{sales}?q=S&p=1", headers=headers)),
        (
            "Invalid change form, 3 errors (errors)",
            lambda headers: client.post(f"{sales}1/change/", invalid, headers=headers),
        ),
        ("Delete confirmation (dialog)", lambda headers: client.get(f"{sales}1/delete/", headers=headers)),
        ("delete_selected confirmation (dialog)", lambda headers: client.post(sales, selected, headers=headers)),
        ("History (dialog)", lambda headers: client.get(f"{sales}1/history/", headers=headers)),
        (
            "Live validation of one field, against the invalid form's page (errors)",
            lambda headers: client.post(live, check if headers else invalid, headers=headers),
        ),
    ]


def cell(result):
    """One side of a row: bytes / gzip / queries / median ms."""
    status, size, zipped, queries, median = result
    return f"{size:,} / {zipped:,} / {queries} / {median:.2f}" + ("" if status == 200 else f" (status {status})")


def main():
    """Seed the in-memory database, then print one table row per interaction."""
    setup_test_environment()
    call_command("migrate", verbosity=0)
    seed()
    client = Client()
    client.force_login(get_user_model().objects.create_superuser("root", "root@example.com", "pw"))
    print(f"Django {django.get_version()}, Python {sys.version.split()[0]}, {settings.SETTINGS_MODULE}, {RUNS} runs")
    print("bytes / gzip / queries / median ms\n")
    print("| Interaction | Full page | Fragment | Time | Gzip |")
    print("|---|---|---|---|---|")
    for label, request in interactions(client):
        full, fragment = measure(request, {}), measure(request, HX)
        time_delta = fragment[4] / full[4] - 1
        gzip_delta = fragment[2] / full[2] - 1
        print(f"| {label} | {cell(full)} | {cell(fragment)} | {time_delta:+.1%} | {gzip_delta:+.1%} |")


if __name__ == "__main__":
    main()
