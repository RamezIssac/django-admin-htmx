/* django-admin-htmx: document-level listeners decide what to send, the server picks the answer. */
(function () {
  "use strict";
  const options = document.currentScript.dataset;
  if (!window.htmx || new URLSearchParams(location.search).has("_popup")) return;

  const MAIN = "#content-main";
  const SLOT = "admin-htmx-messages";
  const OFF = '[data-admin-htmx="off"]';
  const nativeActions = (options.nativeActions || "").split(",").filter(Boolean);

  htmx.config.historyCacheSize = 0;
  htmx.config.refreshOnHistoryMiss = true;
  htmx.config.includeIndicatorStyles = false;
  htmx.config.allowEval = false;
  document.body.setAttribute("hx-sync", "this:replace");

  // the messages slot (theme contract C2): created when the theme has none
  if (!document.getElementById(SLOT)) {
    const slot = document.createElement("div");
    slot.id = SLOT;
    const list = document.querySelector("ul.messagelist");
    (list || document.getElementById("content") || document.querySelector(MAIN)).before(slot);
    if (list) slot.append(list);
  }

  function samePage(url) {
    return url.origin === location.origin && url.pathname === location.pathname;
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
    if (a.target || a.hasAttribute("download") || a.getAttribute("href").startsWith("#") || a.closest(OFF)) return;
    const url = new URL(a.href);
    if (!samePage(url) || !a.closest(MAIN)) return;
    evt.preventDefault();
    send("GET", url.href, a);
  });

  document.addEventListener("submit", function (evt) {
    const form = evt.target;
    if (evt.defaultPrevented || !form.closest(MAIN) || form.closest(OFF)) return;
    // getAttribute: the changelist form has a field named "action", which shadows form.action
    const url = new URL(form.getAttribute("action") || "", location.href);
    if (!samePage(url) || nativeAction(form, evt.submitter)) return;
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

  htmx.onLoad(function (root) {
    if (!root.matches || !root.matches(MAIN)) return;
    if (root.getBoundingClientRect().top < 0) root.scrollIntoView();
    reinitialise(root);
  });
})();
