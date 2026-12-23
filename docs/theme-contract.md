# Theme contract

What an admin theme provides for django-admin-htmx. The stock Django admin theme works with no template change.

| Id | Contract | Stock theme | When missing |
|---|---|---|---|
| C1 | `#content-main` is the root element of the `content` block on the changelist and change form pages | yes | links and forms outside `#content-main` stay normal page requests |
| C2 | `#admin-htmx-messages` wraps the output of the `messages` block | no | the script creates it before `#content`, else before `#content-main`, and moves an existing `ul.messagelist` into it |
| C3 | The element that prints a field's errors has `id="errors-{{ field.field.html_name }}"`; the element that prints the form's non-field errors has `id="errors-__all__"`; the element that prints the error note has `id="errors-__note__"` | no | the script places the slot as the first child of the closest `.form-row` or `td` of the element the server names (the field, an inline row's first visible field), after a field without one, in `#{prefix}-group` for a formset's own errors, else at the top of the form, the note first |
| C4 | Every theme script that initialises a page does it on the `htmx:load` event whose target is `#content-start` or `#content-main`, and the page's configuration is printed inside the region | n/a | widgets of a placed page or of swapped changelist content stay uninitialised |
| C5 | The changelist keeps the ids the admin's own `actions.js` needs: `#result_list`, `#changelist-form`, `#action-toggle`, `input.action-select` | yes | row selection breaks with or without htmx |
| C6 | The `title`, `messages` and `content` blocks render on their own: they read context variables, not variables the template sets outside the block | yes | a fragment renders without those variables (a `<title>` without the site title) |
| C7 | The page heading carries the context `title` and sits outside `#content-main` | yes | a content answer replaces the heading or drops it |
| C8 | `#content-start` wraps everything that differs between two admin pages: the heading, the object tools, the messages, the breadcrumbs and the content. Everything outside it stays mounted across a move | yes: the stock `<main>`. The script also replaces the stock breadcrumbs (`#container > nav`) and the stock sidebar (`#nav-sidebar`), which sit outside it | no page moves: links, saved forms and Back are page loads, changelist controls get content answers (C1, C2, C7) |
| C9 | Chrome outside the region that depends on the page (an active sidebar link) follows the move on `htmx:load` for `#content-start` | handled by the script | the chrome shows the state of the page the document was loaded with |
| C10 | A theme that hides part of a form (tabs, an accordion) shows the part with the first error on the `admin-htmx:errors-placed` event | the script opens the closed `<details>` of a collapsed fieldset | the errors of a hidden part stay hidden until the user opens it |
| C11 | Page-specific CSS is scoped by the `<body>` class. The script copies the fetched page's `<body>` class | yes | a stylesheet of an earlier page, which stays loaded, styles the next one |
| C12 | A widget that sets a field's value from a script reports it on the field: a bubbling `change` event, or select2's `select2:select` and `select2:unselect` | the calendar and clock fill the input without an event: the script checks an input whose value changed when it is left | live validation checks the field at the next Save |
| C13 | A `filter_horizontal` box keeps the stock classes `.selector` and `.selector-chosen` | yes | a check of live validation sends only the selected options of the box |

C2 and C3 put the id on the element that already prints the messages or errors: one place in the theme's template
defines where they appear, for page loads and for fragments.

Note: initialise theme widgets on `htmx:load` for `#content-start` and `#content-main`, not only on
`DOMContentLoaded`, because a placed page and a swapped changelist arrive after the page has loaded.

```js
function init(root) { /* bind the theme's widgets inside root */ }
document.addEventListener("DOMContentLoaded", () => init(document));
document.addEventListener("htmx:load", (event) => {
  if (["content-start", "content-main"].includes(event.target.id)) init(event.target);
});
document.addEventListener("admin-htmx:errors-placed", (event) => {
  /* event.detail.slots: the filled error elements; show the tab that holds the first one */
});
```

## Page moves

With C8 the script fetches the next admin page by htmx and places its `#content-start`. What it does with the rest of
the fetched page:

| Part of the fetched page | What the script does |
|---|---|
| `<title>` | replaces the document's |
| `<body class>` | copied (C11). Note: keep run-time state on `<html>` or in attributes, not in a `<body>` class, because the copy drops a class the server does not print |
| `link[rel=stylesheet]` and `script[src]` outside the region that the document lacks | loaded before the region is placed, in the page's order. Those of earlier pages stay loaded |
| Scripts inside the region, inline or with `src` | run again |
| Inline scripts and styles outside the region | not run. Note: print a page's configuration inside the region, not in a block at the end of `<body>`, because only the region travels (C4) |
| Anything else outside the region | left as it is (C9) |

A script of the admin that the fetched page prints before `admin/js/jquery.init.js` (select2) loads with
`django.jQuery` as the global jQuery, as at a page load. A theme's own global jQuery has its value back after it.

A page without the package's script, without `#content-start`, or of an admin with `htmx_page_moves = False` replaces
the document.

## Live validation

With `htmx_live_validation = True` on an admin the script checks a changed field of the add or change form and the
server answers with that field's errors. The answer goes into the field's C3 slot, or into one the script creates. A
check scrolls nothing and triggers no `admin-htmx:errors-placed`. The script sets and removes the class `errors` on the
slot's `.form-row` or `td`, and removes it from any element of `#content-main` that shows no error any more.

Note: report a value a script sets with a bubbling `change` event on the field, not with a jQuery `trigger("change")`
alone, because a jQuery trigger reaches no native listener (C12).

## Opting out and in

| Attribute | On | Effect |
|---|---|---|
| `data-admin-htmx="off"` | a link, a form or any ancestor | a normal page request |
| `data-admin-htmx="off"` | a field or any ancestor | no live validation starts from the field |
| `data-admin-htmx="dialog"` | a link or any ancestor | the answer opens in the dialog (any admin view the mixin answers with a dialog) |

The stock `a.deletelink` and `a.historylink` (the change form's Delete and History links) open in the dialog with no
attribute. With the page region (C8) every link to the delete confirmation or the history opens in the dialog, with or
without the class.
