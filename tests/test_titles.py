"""Every stock admin page carries its ``title`` in ``<title>`` and in the visible heading, on each theme.

A page request checks the whole page. An htmx request checks what the browser shows after the answer is placed:
``<title>`` and the heading for a content answer, the dialog's title for a dialog answer.
"""

from html.parser import HTMLParser

import pytest
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME

from tests.conftest import HX, SALES

THEMES = {"stock": [], "jazzy-tabler": ["jazzy_tabler"]}
BOOSTED = {**HX, "HX-Boosted": "true"}


def pages(pk):
    """Each stock admin page as ``name: (method, url, data)``; the sales object ``pk`` stands in for any object."""
    obj = f"{SALES}{pk}/"
    return {
        "index": ("get", "/admin/", None),
        "app index": ("get", "/admin/testapp/", None),
        "changelist": ("get", SALES, None),
        "add form": ("get", f"{SALES}add/", None),
        "change form": ("get", f"{obj}change/", None),
        "delete confirmation": ("get", f"{obj}delete/", None),
        "delete selected": ("post", SALES, {"action": "delete_selected", ACTION_CHECKBOX_NAME: [pk]}),
        "history": ("get", f"{obj}history/", None),
        "password change": ("get", "/admin/password_change/", None),
        "password change done": ("get", "/admin/password_change/done/", None),
        "login": ("get", "/admin/login/", None),
        "logout": ("post", "/admin/logout/", None),
    }


PAGES = list(pages(0))
CONTENT = ["changelist", "add form", "change form"]  # pages the mixin answers with the content block
DIALOG = ["delete confirmation", "delete selected", "history"]  # pages the mixin answers in the dialog
PAGE_CHECKS = ["title tag", "meta charset", "meta viewport", "heading"]
CASES = (
    [("page", page, check) for page in PAGES for check in PAGE_CHECKS]
    + [("boosted", page, check) for page in CONTENT + DIALOG for check in PAGE_CHECKS]
    + [("htmx", page, check) for page in CONTENT for check in ("title tag", "heading")]
    + [("htmx", page, "dialog title") for page in DIALOG]
)

# Misses in the theme templates as (theme, mode, page, check), None matching any value. Strict xfails: each case
# fails once its theme is fixed. Django's misses stay; jazzy-tabler's are fixed in django-jazzy-tabler.
KNOWN_MISSES = {
    ("stock", None, None, "meta charset"): "Django: the admin templates have no <meta charset>",
    ("stock", "page", "login", "heading"): "Django: the login page has no heading",
    ("jazzy-tabler", None, "index", "heading"): "jazzy-tabler: the heading is 'Dashboard'",
    ("jazzy-tabler", None, "app index", "heading"): "jazzy-tabler: the heading is the app name",
    ("jazzy-tabler", None, "changelist", "heading"): "jazzy-tabler: the heading is the model name",
    ("jazzy-tabler", None, "change form", "heading"): "jazzy-tabler: the heading is the object",
    ("jazzy-tabler", None, "history", "heading"): "jazzy-tabler: the heading is empty",
    ("jazzy-tabler", None, "login", "heading"): "jazzy-tabler: the heading is the site header",
    ("jazzy-tabler", None, "logout", "heading"): "jazzy-tabler: the heading is the site header",
    ("jazzy-tabler", "page", "password change", "title tag"): "jazzy-tabler: <title> has no site title",
    ("jazzy-tabler", "page", "password change done", "title tag"): "jazzy-tabler: <title> has no site title",
    ("jazzy-tabler", "htmx", None, "title tag"): "jazzy-tabler: the title block reads a variable set outside it",
}


def known_miss(case):
    """The reason ``case`` fails on its theme today, else None."""
    matches = (why for key, why in KNOWN_MISSES.items() if all(k in (None, v) for k, v in zip(key, case, strict=True)))
    return next(matches, None)


class Page(HTMLParser):
    """The parts of an HTML page or fragment the checks read."""

    def __init__(self, html):
        """Parse ``html``: ``<title>``, the two meta tags, the headings, the dialog title."""
        super().__init__()
        self.title = None
        self.charset = self.viewport = False
        self.dialog_title = None
        self.headings = []  # (text, inside #content-main)
        self.stack = []  # open tag names, with a flag on the #content-main element
        self.heading = None  # (depth, text parts) of the heading being read
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        """Record the meta tags and the dialog title, open a heading, push the tag."""
        attrs = dict(attrs)
        self.charset |= tag == "meta" and "charset" in attrs
        self.viewport |= tag == "meta" and attrs.get("name") == "viewport"
        if attrs.get("id") == "admin-htmx-dialog-content":
            self.dialog_title = attrs.get("data-title")
        if self.heading is None and (tag == "h1" or "page-title" in (attrs.get("class") or "").split()):
            self.heading = (len(self.stack), [])
        self.stack.append((tag, attrs.get("id") == "content-main"))

    def handle_endtag(self, tag):
        """Close the innermost open element named ``tag``, and the heading when it is that element."""
        names = [name for name, _ in self.stack]
        if tag not in names:
            return
        depth = len(names) - 1 - names[::-1].index(tag)
        if self.heading and depth == self.heading[0]:
            text = " ".join("".join(self.heading[1]).split())
            self.headings.append((text, any(is_main for _, is_main in self.stack)))
            self.heading = None
        del self.stack[depth:]

    def handle_data(self, data):
        """Collect the text of the first ``<title>`` and of the open heading."""
        if self.stack and self.stack[-1][0] == "title" and not self.title:
            self.title = data
        if self.heading:
            self.heading[1].append(data)


def fetch(client, page, pk, headers=None):
    """The response to ``page`` on the sales object ``pk``."""
    method, url, data = pages(pk)[page]
    return getattr(client, method)(url, data, headers=headers)


@pytest.fixture(params=THEMES)
def theme(request, settings):
    """The admin theme in front of the stock one."""
    settings.INSTALLED_APPS = [*THEMES[request.param], *settings.INSTALLED_APPS]
    return request.param


@pytest.mark.parametrize(("mode", "page", "check"), CASES)
def test_title(theme, mode, page, check, client, admin_user, data, request):
    """``check`` holds on ``page`` under ``theme`` for a page, boosted or htmx request."""
    if reason := known_miss((theme, mode, page, check)):
        request.applymarker(pytest.mark.xfail(reason=reason, strict=True))
    if page != "login":
        client.force_login(admin_user)
    pk = data[0].pk
    full = answer = fetch(client, page, pk)
    title = str(full.context["title"])
    if mode != "page":
        if page == "logout":
            client.force_login(admin_user)
        answer = fetch(client, page, pk, BOOSTED if mode == "boosted" else HX)
    seen = Page(answer.content.decode())
    headings = [text for text, _ in seen.headings]
    if mode == "htmx":  # the answer replaces #content-main: the page's heading outside it stays
        headings = [text for text, inside in Page(full.content.decode()).headings if not inside]
        headings += [text for text, inside in seen.headings if inside]
    if check == "title tag":
        assert seen.title is not None and f"{title} | " in seen.title, seen.title
    elif check == "meta charset":
        assert seen.charset
    elif check == "meta viewport":
        assert seen.viewport
    elif check == "heading":
        assert any(title in text for text in headings), headings
    elif check == "dialog title":
        assert seen.dialog_title == title
