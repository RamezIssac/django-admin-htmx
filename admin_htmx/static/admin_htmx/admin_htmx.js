/* django-admin-htmx: document-level listeners decide what to send, the server picks the answer. */
(function () {
  "use strict";
  const options = document.currentScript.dataset;
  if (!window.htmx || new URLSearchParams(location.search).has("_popup")) return;

  const MAIN = "#content-main";
  const SLOT = "admin-htmx-messages";
  const DIALOG = "admin-htmx-dialog";
  const OFF = '[data-admin-htmx="off"]';
  const DIALOG_LINKS = '[data-admin-htmx="dialog"], a.deletelink, a.historylink';
  const nativeActions = (options.nativeActions || "").split(",").filter(Boolean);

  htmx.config.historyCacheSize = 0;
  htmx.config.refreshOnHistoryMiss = true;
  htmx.config.includeIndicatorStyles = false;
  htmx.config.allowEval = false;
  document.body.setAttribute("hx-sync", "this:replace");
  document.body.setAttribute("hx-history", "false"); // skips the body snapshot htmx takes before each URL push

  // the messages slot (theme contract C2): created when the theme has none
  if (!document.getElementById(SLOT)) {
    const slot = document.createElement("div");
    slot.id = SLOT;
    const list = document.querySelector("ul.messagelist");
    (list || document.getElementById("content") || document.querySelector(MAIN)).before(slot);
    if (list) slot.append(list);
  }

  // the dialog that holds confirmations, action pages and history (answers marked "dialog")
  const dialog = document.createElement("dialog");
  dialog.id = DIALOG;
  const closer = dialog.appendChild(document.createElement("button"));
  closer.type = "button";
  closer.className = "admin-htmx-close";
  closer.textContent = "\u00d7";
  closer.setAttribute("aria-label", (window.gettext || String)("Close"));
  closer.addEventListener("click", () => dialog.close());
  const dialogBody = dialog.appendChild(document.createElement("div"));
  dialogBody.id = `${DIALOG}-body`;
  dialog.addEventListener("close", () => dialogBody.replaceChildren());
  document.body.append(dialog);
  let dialogUrl = location.href;

  // links and forms inside the dialog belong to the URL that rendered it, not to the page behind it
  function pageOf(el) {
    return new URL(dialog.contains(el) ? dialogUrl : location.href);
  }

  function samePage(url, el) {
    const page = pageOf(el);
    return url.origin === page.origin && url.pathname === page.pathname;
  }

  function send(verb, url, source, values) {
    const history = verb === "GET" ? { push: "true" } : { replace: "true" };
    htmx.ajax(verb, url, { source, values, target: MAIN, select: MAIN, swap: "outerHTML", ...history });
  }

  function nativeAction(form, submitter) {
    if (!submitter || submitter.name !== "index") return false;
    const select = form.querySelectorAll('[name="action"]')[Number(submitter.value)];
    return Boolean(select) && nativeActions.includes(select.value);
  }

  document.addEventListener("click", function (evt) {
    const a = evt.target.closest("a[href]");
    if (!a || evt.defaultPrevented || evt.button || evt.metaKey || evt.ctrlKey || evt.shiftKey || evt.altKey) return;
    if (dialog.contains(a) && a.matches(".cancel-link")) {
      evt.preventDefault();
      dialog.close();
      return;
    }
    if (a.target || a.hasAttribute("download") || a.getAttribute("href").startsWith("#") || a.closest(OFF)) return;
    const url = new URL(a.getAttribute("href"), pageOf(a));
    const inPlace = samePage(url, a) && a.closest(`${MAIN}, #${DIALOG}`);
    if (!inPlace && !a.closest(DIALOG_LINKS)) return;
    evt.preventDefault();
    send("GET", url.href, a);
  });

  document.addEventListener("submit", function (evt) {
    const form = evt.target;
    if (evt.defaultPrevented || !form.closest(`${MAIN}, #${DIALOG}`) || form.closest(OFF)) return;
    // getAttribute: the changelist form has a field named "action", which shadows form.action
    const url = new URL(form.getAttribute("action") || "", pageOf(form));
    if (!samePage(url, form) || nativeAction(form, evt.submitter)) return;
    evt.preventDefault();
    const verb = (form.getAttribute("method") || "get").toUpperCase();
    if (verb === "GET") url.search = "";
    const values = {};
    if (evt.submitter && evt.submitter.name) values[evt.submitter.name] = evt.submitter.value;
    send(verb, url.href, form, values);
  });

  function notice(text) {
    const list = document.createElement("ul");
    list.className = "messagelist";
    const item = list.appendChild(document.createElement("li"));
    item.className = "warning";
    item.textContent = text;
    document.getElementById(SLOT).replaceChildren(list);
  }

  // the page a POST answered with gets its own history entry, as after a native submit: Back reloads the list
  function showPage(url, html) {
    history.pushState({ adminHtmx: "page" }, "", url);
    const page = location.href;
    document.open();
    document.write(html);
    document.close();
    window.addEventListener("popstate", function (evt) {
      const fragment = location.href !== page && location.href.split("#")[0] === page.split("#")[0];
      if (!fragment && !(evt.state && evt.state.adminHtmx)) location.reload();
    });
  }

  // an answer without X-Admin-Htmx is a whole page or a file: let the browser have it
  document.body.addEventListener("htmx:beforeSwap", function (evt) {
    const xhr = evt.detail.xhr;
    if (evt.detail.requestConfig.headers["HX-Target"] !== MAIN.slice(1) || xhr.getResponseHeader("X-Admin-Htmx")) {
      return;
    }
    evt.preventDefault(); // htmx neither swaps nor logs the status of an answer handled here
    if (evt.detail.requestConfig.verb === "get") {
      location.assign(xhr.responseURL);
    } else if ((xhr.getResponseHeader("Content-Type") || "").startsWith("text/html")) {
      showPage(xhr.responseURL, xhr.responseText);
    } else {
      notice("The server answered with a file, which was not saved. List this action in htmx_native_actions.");
    }
  });

  // an errors answer (theme contract C3): clear the old errors, create the missing slots, fill them
  const SLOTS = '[id^="errors-"]';
  const NOTE = "errors-__note__";
  const ROW = ".form-row, td";
  const main = () => document.querySelector(MAIN);
  document.body.addEventListener("admin-htmx:errors", function () {
    main().querySelectorAll(SLOTS).forEach((slot) => slot.replaceChildren());
    // what is left is the stock markup of errors a page load printed
    main().querySelectorAll("ul.errorlist, p.errornote").forEach((printed) => printed.remove());
    main().querySelectorAll(".errors").forEach((row) => row.classList.remove("errors"));
  });

  // before htmx places the answer: a slot the theme does not print goes next to the element the server names
  document.body.addEventListener("htmx:beforeSwap", function (evt) {
    if (evt.detail.xhr.getResponseHeader("X-Admin-Htmx") !== "errors") return;
    const answer = document.createElement("template");
    answer.innerHTML = evt.detail.serverResponse;
    answer.content.querySelectorAll(SLOTS).forEach((error) => {
      if (document.getElementById(error.id)) return;
      const slot = document.createElement("div");
      slot.id = error.id;
      const anchor = error.dataset.anchor && document.getElementById(error.dataset.anchor);
      const row = anchor && anchor.closest(ROW);
      const note = document.getElementById(NOTE);
      if (row) row.prepend(slot);
      else if (anchor) anchor.matches("input, select, textarea") ? anchor.after(slot) : anchor.prepend(slot);
      else if (note) note.after(slot);
      else main().querySelector("form").prepend(slot);
    });
  });

  document.body.addEventListener("htmx:afterSwap", function (evt) {
    if (evt.detail.xhr.getResponseHeader("X-Admin-Htmx") !== "errors") return;
    const filled = [...main().querySelectorAll(SLOTS)].filter((slot) => slot.childElementCount);
    filled.forEach((slot) => {
      const row = slot.closest(ROW);
      if (row) row.classList.add("errors");
      for (let fold = slot.closest("details"); fold; fold = fold.parentElement.closest("details")) fold.open = true;
    });
    htmx.trigger(main(), "admin-htmx:errors-placed", { slots: filled }); // a theme shows the parts it hides (C10)
    const first = filled.find((slot) => slot.id !== NOTE);
    if (first) first.scrollIntoView({ block: "center" });
  });

  // stock initialisers add document and window listeners on every call: the next swap removes them
  let region = new AbortController();
  function scoped(init) {
    const add = EventTarget.prototype.addEventListener;
    const targets = [document, window];
    targets.forEach((target) => {
      target.addEventListener = (type, listener, opts) => {
        const options = typeof opts === "object" ? opts : { capture: Boolean(opts) };
        add.call(target, type, listener, { ...options, signal: region.signal });
      };
    });
    try {
      init();
    } finally {
      targets.forEach((target) => delete target.addEventListener);
    }
  }

  // the stock admin scripts that bind once at page load, run again on the swapped region
  function reinitialise(root) {
    region.abort();
    region = new AbortController();
    const checkboxes = root.querySelectorAll("tr input.action-select");
    if (checkboxes.length && window.Actions) scoped(() => window.Actions(checkboxes));
    const filters = document.querySelector('script[src*="admin/js/filters.js"]');
    if (filters) {
      const again = document.createElement("script");
      again.src = filters.src;
      again.nonce = filters.nonce;
      filters.replaceWith(again);
    }
    const shortcuts = window.DateTimeShortcuts;
    if (shortcuts && root.querySelector(".vDateField, .vTimeField")) {
      document.querySelectorAll(".datetimeshortcuts, body > .calendarbox, body > .clockbox").forEach((el) => el.remove());
      ["calendars", "calendarInputs", "clockInputs", "dismissCalendarFunc", "dismissClockFunc"].forEach((name) => {
        shortcuts[name].length = 0;
      });
      scoped(shortcuts.init);
    }
    const $ = window.django && window.django.jQuery;
    if ($ && $.fn.djangoAdminSelect2) $(root).find(".admin-autocomplete").not("[name*=__prefix__]").djangoAdminSelect2();
  }

  document.body.addEventListener("htmx:afterSwap", function (evt) {
    if (evt.detail.target !== dialogBody) return;
    dialogUrl = new URL(evt.detail.pathInfo.responsePath, location.href).href;
    dialog.setAttribute("aria-label", dialogBody.querySelector(`#${DIALOG}-content`).dataset.title);
    if (!dialog.open) dialog.showModal();
  });

  htmx.onLoad(function (root) {
    if (!root.matches || !root.matches(MAIN)) return;
    dialog.close();
    if (root.getBoundingClientRect().top < 0) root.scrollIntoView();
    reinitialise(root);
  });
})();
