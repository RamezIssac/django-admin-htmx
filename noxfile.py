"""Test matrix and lint, run with nox (https://nox.thea.codes).

uvx nox                              # everything: lint and the whole matrix
uvx nox -s lint
uvx nox -s tests                     # the whole matrix
uvx nox -s "tests(django=6.1)"       # one combination (see `uvx nox -l`)
uvx nox -s tests -- -k checks        # extra args go to pytest
uvx nox -s tests_browser_jazzy       # the browser tests on django-jazzy-tabler, outside the defaults
"""

from __future__ import annotations

import os

import nox

nox.needs_version = ">=2025.2.9"
nox.options.default_venv_backend = "uv"
nox.options.reuse_venv = "yes"
nox.options.sessions = ["lint", "tests", "tests_browser"]

PYPROJECT = nox.project.load_toml("pyproject.toml")

# Django version and the lowest Python it supports within the package's range.
DJANGOS = {"5.2": "3.11", "6.1": "3.13"}

MATRIX = [nox.param(python, django, id=f"django={django}") for django, python in DJANGOS.items()] + [
    # Python 3.12 lies between the rows' Pythons; one extra row covers it.
    nox.param("3.12", "5.2", id="django=5.2, python=3.12"),
]


def django_spec(version: str) -> str:
    """The requirement that pins one Django feature release."""
    major, minor = version.split(".")
    return f"django>={version},<{major}.{int(minor) + 1}"


@nox.session
@nox.parametrize("python, django", MATRIX)
def tests(session: nox.Session, django: str) -> None:
    """The test suite on one Django and Python combination."""
    session.install("-e", ".", *nox.project.dependency_groups(PYPROJECT, "dev"), django_spec(django))
    session.run("pytest", "-q", "-rs", *session.posargs)


def browser(session: nox.Session, *args: str) -> None:
    """The browser tests on the newest Django, in Chromium, with pytest ``args``; CI also installs system libraries."""
    session.install("-e", ".", *nox.project.dependency_groups(PYPROJECT, "dev", "browser"), django_spec("6.1"))
    session.run("playwright", "install", *(["--with-deps"] if os.environ.get("CI") else []), "chromium")
    session.run("pytest", "-q", "-rs", *args, "tests/browser", *session.posargs)


@nox.session(python="3.13")
def tests_browser(session: nox.Session) -> None:
    """The browser tests on the stock theme."""
    browser(session)


@nox.session(python="3.13")
def tests_browser_jazzy(session: nox.Session) -> None:
    """The browser tests with django-jazzy-tabler in front of the stock theme; run on demand, outside CI."""
    browser(session, "--ds", "tests.settings_jazzy")


@nox.session(python="3.12")
def lint(session: nox.Session) -> None:
    """ruff check, ruff format --check and zizmor (the workflows), with the versions of the lint group."""
    session.install(*nox.project.dependency_groups(PYPROJECT, "lint"))
    session.run("ruff", "check", ".")
    session.run("ruff", "format", "--check", ".")
    session.run("zizmor", "--offline", ".github/workflows")
