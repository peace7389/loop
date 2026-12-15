// track.js: tells the page's own server what a visitor opens and clicks here, for the owner's visitor dashboard (viewer/visitors.html,
// harness/traffic.py, 2026-12-14). Nothing typed is ever sent: of a click, only the visible name of what was clicked; of a list, the
// choice. It runs only when the page comes from its server (control.py gives the browser its loop_vid cookie), never in an exported copy,
// and a failed report is dropped without a word: the page itself never waits for it.
(() => {
  "use strict";
  if (!/^https?:$/.test(location.protocol) || !/(?:^|;\s*)loop_vid=[0-9a-f]{16,32}(?:;|$)/.test(document.cookie)) return;
  const pl = Math.random().toString(36).slice(2, 10);   // this page load
  let queue = [], view = null, item = null, since = Date.now(), active = 0, seen = 0, visible = document.visibilityState === "visible";
  let lastClick = "", lastClickT = 0, raf = 0;

  // the view open now: the page's own address without a key and without the item picked (that is its own event)
  const where = () => {
    const q = new URLSearchParams(location.search), keep = new URLSearchParams();
    for (const k of ["session", "tab", "brief", "from"]) if (q.get(k)) keep.set(k, q.get(k));
    const s = keep.toString();
    return location.pathname + (s ? "?" + s : "");
  };
  const add = (e) => { queue.push(Object.assign({ t: Date.now() }, e)); if (queue.length >= 40) send(false); };
  const count = () => { const t = Date.now(); if (visible) active += t - since; since = t; };
  const measure = () => {   // how far down the view has been seen, in percent of its height
    const d = document.documentElement, h = Math.max(d.scrollHeight, document.body ? document.body.scrollHeight : 0);
    seen = Math.max(seen, h <= innerHeight ? 100 : Math.min(100, Math.round(100 * (scrollY + innerHeight) / h)));
  };
  // the time the view was in front since the last report (closing: the view is left, so its depth is sent even without time)
  function reportTime(closing) {
    if (view === null) return;
    count();
    if (active > 500 || (closing && seen)) add({ ev: "time", view, s: Math.round(active / 1000), depth: seen });
    active = 0;
  }
  function changed() {
    const v = where();
    if (v !== view) { reportTime(true); view = v; seen = 0; since = Date.now(); add({ ev: "view", view: v }); setTimeout(measure, 1500); }
    const it = new URLSearchParams(location.search).get("item");
    if (it && it !== item) add({ ev: "item", item: it });
    item = it;
  }
  function send(leaving) {
    if (!queue.length) return;
    const body = JSON.stringify({ pl, now: Date.now(), ev: queue.splice(0, 60) });
    if (leaving && navigator.sendBeacon && navigator.sendBeacon("/api/beacon", new Blob([body], { type: "application/json" }))) return;
    fetch("/api/beacon", { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true, credentials: "same-origin" }).catch(() => {});
  }

  // the screen and the browser, once per page load (Chrome also tells its device model and the exact system and browser versions)
  async function env() {
    const e = { ev: "env", screen: `${screen.width}x${screen.height}`, vp: `${innerWidth}x${innerHeight}`, dpr: devicePixelRatio,
      tz: Intl.DateTimeFormat().resolvedOptions().timeZone || "", dark: matchMedia("(prefers-color-scheme: dark)").matches,
      touch: navigator.maxTouchPoints > 0, langs: (navigator.languages || [navigator.language]).slice(0, 5) };
    try {
      const u = navigator.userAgentData;
      if (u && u.getHighEntropyValues) {
        const h = await u.getHighEntropyValues(["model", "platformVersion", "fullVersionList"]);
        e.platform = u.platform; e.pver = h.platformVersion;
        if (h.model) e.model = h.model;
        const list = h.fullVersionList || [], b = list.find((x) => !/Not.?A.?Brand|Chromium/i.test(x.brand)) || list[0];
        if (b) e.bver = `${b.brand.replace(/^Google /, "")} ${String(b.version).split(".")[0]}`;
      }
    } catch (x) { /* not Chrome, or it said no: the User-Agent text stays */ }
    return e;
  }

  // the visible name of what was clicked: its own short text, else its label or hover text; a row of a table by its first two cells
  const pick = (s) => (s || "").replace(/\s+/g, " ").trim();
  function name(el) {
    const own = pick(el.innerText || el.textContent), aria = pick(el.getAttribute("aria-label")), title = pick(el.getAttribute("title"));
    const row = el.tagName === "TR" && el.cells.length ? [...el.cells].slice(0, 2).map((c) => pick(c.innerText)).filter(Boolean).join(" · ") : "";
    let s = aria || (own && own.length <= 60 ? own : "") || row || pick(el.getAttribute("alt")) || title || (own.length > 60 ? own.slice(0, 57) + "…" : own);
    if (!s && el.querySelector) { const t = el.querySelector("title"); s = pick(t && t.textContent); }   // an SVG mark's own title
    return s.slice(0, 80) || el.tagName.toLowerCase();
  }
  const TEXTBOX = "input[type=text],input[type=search],input[type=number],input[type=password],input[type=email],input:not([type]),textarea,[contenteditable]";
  const CONTROL = "a,button,summary,select,input,label,[role=button],[role=tab],[role=link],[role=menuitem],[data-act],[data-ch]";
  document.addEventListener("click", (ev) => {
    const t = ev.target instanceof Element ? ev.target : ev.target && ev.target.parentElement;
    if (!t || t.closest(TEXTBOX)) return;   // a text box: nothing about it
    const lab = t.closest("label");
    if (lab && !t.matches("input") && (lab.control || lab.querySelector("input"))) return;   // its box's own click follows: counted there
    const el = t.closest(CONTROL) || t.closest("[title]") || t;   // the control clicked, before any hover text inside it
    if (el.matches("select")) return;   // a list: opening it is no choice; the choice is counted once, by "change" below (2026-12-15: it was counted twice)
    let label = name(el);
    if (el.matches("input[type=checkbox],input[type=radio]")) {
      const l = el.closest("label") || (el.labels && el.labels[0]);
      label = `${el.checked ? "ticked" : "unticked"} “${l ? name(l) : name(el)}”`;
    }
    const now = Date.now();
    if (label === lastClick && now - lastClickT < 400) return;   // a double click: once
    lastClick = label; lastClickT = now;
    add({ ev: "click", label: label.slice(0, 80), tag: el.tagName.toLowerCase(), view: where() });
  }, true);
  document.addEventListener("change", (ev) => {   // a choice in a list: which choice (the page's own words)
    const t = ev.target;
    if (!t || !t.matches || !t.matches("select")) return;
    const o = t.selectedOptions && t.selectedOptions[0], l = t.closest("label") || (t.labels && t.labels[0]);
    const of = pick(t.getAttribute("aria-label")) || pick(t.getAttribute("title")) || (l ? name(l) : "");
    add({ ev: "click", label: `chose “${pick(o && o.text).slice(0, 40)}”${of ? " in " + of.slice(0, 30) : ""}`, tag: "select", view: where() });
  }, true);

  addEventListener("scroll", () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; measure(); }); }, { passive: true, capture: true });
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") { reportTime(false); visible = false; add({ ev: "hide" }); send(true); }
    else { visible = true; since = Date.now(); add({ ev: "back" }); }
  });
  addEventListener("pagehide", () => { reportTime(true); send(true); });

  // the page changes its view by changing its address (history.pushState / replaceState) and the browser's Back: each is a view
  for (const m of ["pushState", "replaceState"]) {
    const f = history[m];
    history[m] = function (...a) { const r = f.apply(this, a); setTimeout(changed, 0); return r; };
  }
  addEventListener("popstate", () => setTimeout(changed, 0));

  changed();
  env().then(add);
  setInterval(() => send(false), 15000);
  setInterval(() => { if (visible) reportTime(false); }, 60000);
})();
