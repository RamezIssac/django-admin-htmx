# Theme contract

What an admin theme provides for django-admin-htmx. The stock Django admin theme works with no template change.

| Id | Contract | Stock theme | When missing |
|---|---|---|---|
| C1 | `#content-main` is the root element of the `content` block on the changelist and change form pages | yes | links and forms outside `#content-main` stay normal page requests |
| C2 | `#admin-htmx-messages` wraps the output of the `messages` block | no | the script creates it before `#content`, else before `#content-main`, and moves an existing `ul.messagelist` into it |
| C3 | The element that prints a field's errors has `id="errors-{{ field.field.html_name }}"`; the element that prints the form's non-field errors has `id="errors-__all__"` | no | the script places the slot as the first child of the closest `.form-row` or `td` of the element the server names (the field, an inline row's first visible field), in `#{prefix}-group` for a formset's own errors, else at the top of the form |
| C4 | Theme scripts initialise widgets inside `#content-main` on the `htmx:load` event whose target is `#content-main` | n/a | widgets in swapped changelist content stay uninitialised |
| C5 | The changelist keeps the ids the admin's own `actions.js` needs: `#result_list`, `#changelist-form`, `#action-toggle`, `input.action-select` | yes | row selection breaks with or without htmx |
| C6 | The `title`, `messages` and `content` blocks render on their own: they read context variables, not variables the template sets outside the block | yes | a fragment renders without those variables (a `<title>` without the site title) |
| C7 | The page heading carries the context `title` and sits outside `#content-main` | yes | a content answer replaces the heading or drops it |

C2 and C3 put the id on the element that already prints the messages or errors: one place in the theme's template
defines where they appear, for page loads and for fragments.

Note: re-initialise theme widgets on `htmx:load` for `#content-main`, not only on `DOMContentLoaded`, because a swapped
changelist arrives after the page has loaded.

```js
function init(root) { /* bind the theme's widgets inside root */ }
document.addEventListener("DOMContentLoaded", () => init(document));
document.addEventListener("htmx:load", (event) => {
  if (event.target.id === "content-main") init(event.target);
});
```

## Opting out and in

| Attribute | On | Effect |
|---|---|---|
| `data-admin-htmx="off"` | a link, a form or any ancestor | a normal page request |
| `data-admin-htmx="dialog"` | a link or any ancestor | the answer opens in the dialog (any admin view the mixin answers with a dialog) |

The stock `a.deletelink` and `a.historylink` (the change form's Delete and History links) open in the dialog with no
attribute.
