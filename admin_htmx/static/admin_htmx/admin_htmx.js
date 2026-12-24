/* django-admin-htmx: document-level listeners decide what to send, the server picks the answer. */
(function () {
  "use strict";
  let options = document.currentScript.dataset; // of the page in the document: a placed page brings its own
  if (!window.htmx || new URLSearchParams(location.search).has("_popup")) return;

  const MAIN = "#content-main";
  const PAGE = "#content-start"; // the page region (theme contract C8): what differs between two admin pages
  const SCRIPT = 'script[src*="admin_htmx/admin_htmx.js"]';
  const JQUERY_INIT = 'script[src*="admin/js/jquery.init.js"]';
  const SLOT = "admin-htmx-messages";
  const DIALOG = "admin-htmx-dialog";
  const OFF = '[data-admin-htmx="off"]';
  const DIALOG_LINKS = '[data-admin-htmx="dialog"], a.deletelink, a.historylink';
  const CHECK = "_validate"; // the parameter of a live validation request, a check (S18)
  const isCheck = (evt) => evt.detail.requestConfig.formData.has(CHECK);

  htmx.config.historyCacheSize = 0;
  htmx.config.refreshOnHistoryMiss = true;
  htmx.config.includeIndicatorStyles = false;
  htmx.config.allowEval = false;
  document.body.setAttribute("hx-sync", "this:replace");
  document.body.setAttribute("hx-history", "false"); // skips the body snapshot htmx takes before each URL push

  // the messages slot (theme contract C2): created when the theme has none, again for each placed page
  function messagesSlot() {
    if (document.getElementById(SLOT)) return;
    const slot = document.createElement("div");
    slot.id = SLOT;
    const list = document.querySelector("ul.messagelist");
    (list || document.getElementById("content") || document.querySelector(MAIN)).before(slot);
    if (list) slot.append(list);
  }
  messagesSlot();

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

  // with a page region every request asks for it and gets the stock page; without one, for the content region
  let move = null; // the page move in flight: its scroll position, and whether Back or Forward started it
  function send(verb, url, source, values) {
    const target = pageRegion() ? PAGE : MAIN;
    move = null;
    htmx.ajax(verb, url, { source, values, target, select: target, swap: "outerHTML" });
  }

  // the script keeps the history: one entry per address shown, each with its scroll position (D7)
  let shown = location.href;
  const entryId = () => (history.state && history.state.adminHtmxMove) || 0;
  let entry = entryId();
  const tops = new Map();
  window.addEventListener("scroll", () => tops.set(entry, scrollY), { passive: true });
  const address = (url) => url.split("#")[0];
  function remember(url) {
    if (address(url) !== address(location.href)) {
      entry = Date.now();
      history[move && move.back ? "replaceState" : "pushState"]({ adminHtmxMove: entry }, "", url);
    }
    shown = location.href;
  }
  // Back and Forward fetch the page again and place it; without a page region they reload
  window.addEventListener("popstate", function () {
    if (address(location.href) === address(shown)) return;
    shown = location.href;
    entry = entryId();
    if (!pageMove(new URL(location.href), true, tops.get(entry) || 0)) location.reload();
  });

  function nativeAction(form, submitter) {
    if (!submitter || submitter.name !== "index") return false;
    const select = form.querySelectorAll('[name="action"]')[Number(submitter.value)];
    return Boolean(select) && (options.nativeActions || "").split(",").includes(select.value);
  }

  // the request a click on a link becomes: its URL, and whether it is a page move; none for a link left to the browser
  function asked(a) {
    if (a.target || a.hasAttribute("download") || a.getAttribute("href").startsWith("#") || a.closest(OFF)) return null;
    const url = new URL(a.getAttribute("href"), pageOf(a));
    const inPlace = samePage(url, a) && a.closest(`${MAIN}, #${DIALOG}`);
    const moves = !inPlace && !a.closest(DIALOG_LINKS);
    return moves && !movable(url) ? null : { url, moves };
  }

  const plain = (evt) => !(evt.button || evt.metaKey || evt.ctrlKey || evt.shiftKey || evt.altKey);
  document.addEventListener("click", function (evt) {
    const a = evt.target.closest("a[href]");
    if (!a || evt.defaultPrevented || !plain(evt)) return;
    if (dialog.contains(a) && a.matches(".cancel-link")) {
      evt.preventDefault();
      dialog.close();
      return;
    }
    const ask = asked(a);
    if (!ask) return;
    evt.preventDefault();
    clicking = true;
    ask.moves ? pageMove(ask.url) : send("GET", ask.url.href, a);
    clicking = false;
  });

  // preload (S19): the GET a click on a link sends starts at the press, or after a rest of the pointer on the link
  let early = null; // the preload: its URL, its start, its XHR and the promise of its end
  let dwell = 0; // the timer of a rest
  let clicking = false; // a click is sending its request, which takes the preload of its URL
  const held = (url) => early && early.url === url && Date.now() - early.at < 5000; // it waits 5 seconds for its click
  function drop() {
    clearTimeout(dwell);
    if (early) early.xhr.abort();
    early = null;
  }
  function preload(url) {
    if (held(url) || document.querySelector(BUSY)) return;
    drop();
    const xhr = new XMLHttpRequest();
    xhr.open("GET", url);
    const headers = { Request: "true", Target: PAGE.slice(1), "Current-URL": location.href, Preloaded: "true" };
    Object.entries(headers).forEach(([name, value]) => xhr.setRequestHeader(`HX-${name}`, value));
    early = { url, at: Date.now(), xhr, ended: new Promise((done) => xhr.addEventListener("loadend", done)) };
    xhr.send();
  }
  function eager(evt) {
    const a = evt.target.closest("a[href]");
    if (!a || a.contains(evt.relatedTarget)) return; // a pointer that moves inside the link neither enters nor leaves
    const press = evt.type === "mousedown";
    if (!press && evt.pointerType !== "mouse") return; // a finger rests on nothing: its scroll leaves a pointerover
    if (!press) clearTimeout(dwell);
    if (evt.type === "pointerout") return void (early && early.xhr.readyState < 4 && drop());
    const mode = options.preload;
    const wanted = press ? mode !== "off" && plain(evt) : mode === "hover" && !(navigator.connection || {}).saveData;
    const ask = wanted && pageRegion() && asked(a);
    if (!ask || ask.url.pathname === `${options.adminRoot}logout/`) return;
    if (press) preload(ask.url.href);
    else dwell = setTimeout(preload, 65, ask.url.href); // a rest is 65 ms
  }
  ["mousedown", "pointerover", "pointerout"].forEach((type) => document.addEventListener(type, eager));

  // the XHR of the click takes the answer of its preload, which htmx handles as its own; 204 or none: it asks again
  function take(xhr) {
    const { xhr: pre, ended } = early;
    early = null;
    let live = true;
    xhr.send = (body) =>
      ended.then(() => {
        if (!live) return;
        delete xhr.send;
        delete xhr.abort;
        if (!pre.status || pre.status === 204) return xhr.send(body);
        const answer = ["status", "response", "responseText", "responseURL"];
        answer.forEach((name) => Object.defineProperty(xhr, name, { get: () => pre[name] }));
        xhr.getResponseHeader = (name) => pre.getResponseHeader(name);
        xhr.getAllResponseHeaders = () => pre.getAllResponseHeaders();
        xhr.onload();
      });
    xhr.abort = () => {
      live = false;
      pre.abort();
      xhr.onabort();
    };
  }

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
    history[move && move.back ? "replaceState" : "pushState"]({ adminHtmx: "page" }, "", url);
    const page = location.href;
    document.open();
    document.write(html);
    document.close();
    window.addEventListener("popstate", function (evt) {
      const fragment = location.href !== page && location.href.split("#")[0] === page.split("#")[0];
      if (!fragment && !(evt.state && evt.state.adminHtmx)) location.reload();
    });
  }

  // the page region of the document, and whether a fetched page can take its place: both need page moves left on
  const pageRegion = () => options.pageMoves !== "off" && document.querySelector(PAGE);
  function placeable(page) {
    const script = page.querySelector(SCRIPT);
    return pageRegion() && page.querySelector(PAGE) && script && script.dataset.pageMoves !== "off";
  }

  function load(els) {
    const loads = els.map((el) => {
      const copy = document.createElement(el.localName);
      [...el.attributes].forEach((a) => copy.setAttribute(a.name, a.value));
      copy.async = false; // scripts run in the page's order
      const loaded = new Promise((done) => (copy.onload = copy.onerror = done));
      document.head.append(copy);
      return loaded;
    });
    return Promise.all(loads);
  }

  // the stylesheets and scripts a fetched page has outside its region and the document lacks, loaded before the swap
  function assets(page, base) {
    const missing = [...page.querySelectorAll('link[rel="stylesheet"][href], script[src]')].filter((el) => {
      const attr = el.localName === "script" ? "src" : "href";
      const url = new URL(el.getAttribute(attr), base).href;
      return !el.closest(PAGE) && ![...document.querySelectorAll(el.localName)].some((have) => have[attr] === url);
    });
    // a script printed before jquery.init.js finds the admin's jQuery as the global one, as at a page load
    const init = page.querySelector(JQUERY_INIT);
    const admin$ = document.querySelector(JQUERY_INIT) && window.django && window.django.jQuery;
    const beforeInit = (el) => el.compareDocumentPosition(init) & Node.DOCUMENT_POSITION_FOLLOWING;
    const early = admin$ && init ? missing.filter((el) => el.localName === "script" && beforeInit(el)) : [];
    const theirs = { jQuery: window.jQuery, $: window.$ };
    if (early.length) window.jQuery = window.$ = admin$;
    const loaded = load(early).then(() => {
      if (early.length) Object.assign(window, theirs);
      return load(missing.filter((el) => !early.includes(el)));
    });
    // one task later the ready handlers of the loaded scripts have run: the region arrives after them
    const ready = loaded.then(() => new Promise((done) => setTimeout(done)));
    return Promise.race([ready, new Promise((done) => setTimeout(done, 3000))]);
  }

  // a fetched page takes the place of the one in the document: its address, options, body class, breadcrumbs, region
  const crumbs = (doc) => doc.querySelector("#container > nav:has(.breadcrumbs)"); // stock: outside the region
  function place(page, detail) {
    remember(detail.xhr.responseURL + (move?.hash || ""));
    options = page.querySelector(SCRIPT).dataset;
    document.body.className = page.body.className;
    if (crumbs(document)) crumbs(document).remove();
    if (crumbs(page)) document.querySelector("#main").before(crumbs(page));
    const sidebar = document.querySelector("#nav-sidebar") ? "#nav-sidebar:innerHTML" : undefined;
    const how = { select: PAGE, selectOOB: sidebar, eventInfo: detail, contextElement: document.body };
    htmx.swap(pageRegion(), detail.xhr.responseText, { swapStyle: "outerHTML" }, how);
    // a page move starts at the top, its anchor or where Back finds it, at once; a request of the page keeps its place
    const anchor = move?.hash && !move.back && document.getElementById(move.hash.slice(1));
    if (anchor) anchor.scrollIntoView({ behavior: "instant" });
    else if (move) {
      const to = { top: move.top, behavior: "instant" };
      scrollTo(to);
      if (move.back) requestAnimationFrame(() => scrollTo(to)); // over the browser's own restore, smooth in some themes
    } else if (main()?.getBoundingClientRect().top < 0) main().scrollIntoView({ behavior: "instant" });
    move = null;
  }

  // a move to another admin page: its stock page comes back and its region is placed
  const inAdmin = (url) => url.origin === location.origin && url.pathname.startsWith(options.adminRoot);
  const movable = (url) => inAdmin(url) && pageRegion() && !url.searchParams.has("_popup");
  function pageMove(url, back = false, top = 0) {
    const able = movable(url);
    if (able) {
      send("GET", url.href);
      move = { back, top, hash: url.hash };
    }
    return able;
  }

  // a move the XHR cannot finish (the network, a redirect to another origin) is left to the browser
  document.body.addEventListener("htmx:sendError", function (evt) {
    const request = evt.detail.requestConfig;
    if (request.headers["HX-Target"] === PAGE.slice(1) && request.verb === "get") location.assign(request.path);
  });

  // a saved form or a deleted object answers with HX-Redirect: follow it as a page move
  document.body.addEventListener("htmx:beforeOnLoad", function (evt) {
    const to = evt.detail.xhr.getResponseHeader("HX-Redirect");
    if (to && pageMove(new URL(to, location.href), move?.back, move?.top)) evt.preventDefault();
  });

  // an answer without X-Admin-Htmx is a page or a file: place the page's region, else let the browser have it (S14)
  let turn = 0;
  let fresh = new WeakSet(); // the checks in flight (S18) that no other request has overtaken
  document.body.addEventListener("htmx:beforeRequest", function (evt) {
    if (!isCheck(evt)) {
      turn++;
      fresh = new WeakSet(); // the answer of a save or a move says more than a check sent before it
      if (clicking && held(evt.detail.pathInfo.requestPath)) take(evt.detail.xhr);
      drop(); // any other request ends the preload (S19)
    } else if (document.querySelector(BUSY)) evt.preventDefault(); // no check starts while another request runs
    else fresh.add(evt.detail.xhr);
  });
  document.body.addEventListener("htmx:beforeSwap", function (evt) {
    const xhr = evt.detail.xhr;
    const answer = xhr.getResponseHeader("X-Admin-Htmx");
    if (answer === "content") remember(xhr.responseURL);
    if (![MAIN, PAGE].includes(`#${evt.detail.requestConfig.headers["HX-Target"]}`) || answer) return;
    evt.preventDefault(); // htmx neither swaps nor logs the status of an answer handled here
    const html = (xhr.getResponseHeader("Content-Type") || "").startsWith("text/html");
    const page = html && new DOMParser().parseFromString(xhr.responseText, "text/html");
    const get = evt.detail.requestConfig.verb === "get";
    const mine = turn;
    if (page && xhr.status < 400 && placeable(page)) {
      assets(page, xhr.responseURL).then(() => mine === turn && place(page, evt.detail)); // a later request wins
    } else if (html && (!get || inAdmin(new URL(xhr.responseURL)))) {
      showPage(xhr.responseURL, xhr.responseText);
    } else if (get) {
      location.assign(xhr.responseURL); // a file, or a page outside the admin
    } else {
      notice("The server answered with a file, which was not saved. List this action in htmx_native_actions.");
    }
  });

  // an errors answer (theme contract C3): clear the old errors, create the missing slots, fill them
  const SLOTS = '[id^="errors-"]';
  const NOTE = "errors-__note__";
  const ROW = ".form-row, td";
  const SHOWN = `${SLOTS}:not(#${NOTE}) > *, ul.errorlist`; // an error on the page: in a slot, or as a page printed it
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
    if (isCheck(evt) && !fresh.has(evt.detail.xhr)) {
      evt.preventDefault(); // a check another request overtook says nothing
      return;
    }
    const answer = document.createElement("template");
    answer.innerHTML = evt.detail.serverResponse;
    answer.content.querySelectorAll(SLOTS).forEach((error) => {
      document.getElementById(`id_${error.id.slice(7)}_error`)?.remove(); // the field's list, as a page printed it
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
    main().querySelectorAll(".errors").forEach((row) => row.querySelector(SHOWN) || row.classList.remove("errors"));
    filled.forEach((slot) => {
      const row = slot.closest(ROW);
      if (row) row.classList.add("errors");
      for (let fold = slot.closest("details"); fold; fold = fold.parentElement.closest("details")) fold.open = true;
    });
    if (isCheck(evt)) {
      // a check (S18) leaves the view where it is; the note of the last save goes with the last error
      unchecked.clear();
      if (!main().querySelector(SHOWN)) main().querySelectorAll("p.errornote").forEach((note) => note.remove());
      return;
    }
    htmx.trigger(main(), "admin-htmx:errors-placed", { slots: filled }); // a theme shows the parts it hides (C10)
    const first = filled.find((slot) => slot.id !== NOTE);
    if (first) first.scrollIntoView({ block: "center" });
  });

  // live validation (S18): the server checks a changed field of the add or change form and saves nothing
  const checker = document.body.appendChild(document.createElement("span")); // the source of every check
  checker.id = "admin-htmx-check";
  checker.setAttribute("hx-sync", "this:queue last"); // a check waits for the one in flight: answers land in order
  const BUSY = `.htmx-request:not(#${checker.id})`; // a request in flight that is not a check
  const unchecked = new Set(); // the fields changed since the last answered check
  const sent = new WeakMap(); // the value each field had at its last check
  function check(field) {
    const form = field.form;
    const skipped = ["file", "password"].includes(field.type) || field.closest(`${OFF}, .selector`);
    if (options.liveValidation !== "on" || !form || !form.closest(MAIN) || !field.name || skipped) return;
    const url = new URL(form.getAttribute("action") || "", location.href);
    const posts = (form.getAttribute("method") || "").toLowerCase() === "post";
    const ownForm = posts && samePage(url, form) && /\/(add|change)\/$/.test(url.pathname);
    if (!ownForm || field.name.includes("__prefix__")) return;
    // the form as a submit sends it, without files and passwords, with every chosen option of a filter_horizontal
    const data = new FormData(form);
    [...data].forEach(([name, value]) => value instanceof File && data.delete(name));
    form.querySelectorAll("input[type=password]").forEach((secret) => data.delete(secret.name));
    form.querySelectorAll(".selector-chosen select").forEach((box) => {
      data.delete(box.name);
      [...box.options].forEach((option) => data.append(box.name, option.value));
    });
    unchecked.add(field.name).forEach((name) => data.append(CHECK, name));
    sent.set(field, field.value);
    htmx.ajax("POST", url.href, { source: checker, values: data, swap: "none ignoreTitle:true" });
  }
  document.addEventListener("change", (evt) => check(evt.target));
  // a script that fills an input (the stock calendar and clock) fires no change: the input is checked when left
  document.addEventListener("focusout", function (evt) {
    const field = evt.target;
    if ("defaultValue" in field && field.value !== (sent.get(field) ?? field.defaultValue)) check(field);
  });
  // select2 reports a choice through events of its jQuery alone, which no native listener hears
  new Set([window.jQuery, window.django && window.django.jQuery]).forEach(($) => {
    if ($) $(document).on("select2:select select2:unselect", (evt) => check(evt.target));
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
      attempt(init);
    } finally {
      targets.forEach((target) => delete target.addEventListener);
    }
  }

  // one widget that fails to initialise leaves the others their turn
  function attempt(init) {
    try {
      init();
    } catch (error) {
      console.error(error);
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
    const lookups = ".admin-autocomplete:not([name*=__prefix__], .select2-hidden-accessible)";
    if ($ && $.fn.djangoAdminSelect2) attempt(() => $(root).find(lookups).djangoAdminSelect2());
    if (!$ || !root.matches(PAGE)) return;
    // a placed page: the sidebar filter, and a form's filter_horizontal, inline formsets and related-object links
    if (window.initSidebarQuickFilter) attempt(window.initSidebarQuickFilter);
    root.querySelectorAll("select.selectfilter, select.selectfilterstacked").forEach((el) => {
      if (!window.SelectFilter || el.closest(".selector")) return;
      scoped(() => window.SelectFilter.init(el.id, el.dataset.fieldName, parseInt(el.dataset.isStacked, 10)));
    });
    $(root).find(".js-inline-admin-formset").each(function () {
      const { inlineType, inlineFormset } = $(this).data();
      const stacked = inlineType === "stacked";
      const inGroup = stacked ? ".inline-related" : ".tabular.inline-related tbody:first > tr.form-row";
      const rows = `${inlineFormset.name}-group ${inGroup}`;
      const formset = stacked ? "stackedFormset" : "tabularFormset";
      if (!this.querySelector(".add-row")) attempt(() => $(rows)[formset](rows, inlineFormset.options));
    });
    attempt(() => $(root).find(".related-widget-wrapper select").trigger("change"));
  }

  document.body.addEventListener("htmx:afterSwap", function (evt) {
    if (evt.detail.target !== dialogBody) return;
    dialogUrl = new URL(evt.detail.pathInfo.responsePath, location.href).href;
    dialog.setAttribute("aria-label", dialogBody.querySelector(`#${DIALOG}-content`).dataset.title);
    if (!dialog.open) dialog.showModal();
  });

  htmx.onLoad(function (root) {
    if (!root.matches || !root.matches(`${MAIN}, ${PAGE}`)) return;
    dialog.close();
    messagesSlot();
    unchecked.clear();
    reinitialise(root);
    if (root.matches(MAIN) && root.getBoundingClientRect().top < 0) root.scrollIntoView({ behavior: "instant" });
  });
})();
