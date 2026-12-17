"""Static and browser verification for the KrLaw GitHub Pages site.

  python3 scripts/check_site.py           (static checks, stdlib only)
  python3 scripts/check_site.py --browser (also run Playwright browser tests)
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import re
import socketserver
import sys
import threading
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
RESULTS = ROOT / "results"
PAGES = ["index.html", "about.html", "lean.html", "explore.html", "method.html"]


class PageInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.elements: list[tuple[str, dict[str, str]]] = []
        self.skip_links: list[dict[str, str]] = []
        self.mains: list[dict[str, str]] = []
        self.top_navs: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        d = {k: (v or "") for k, v in attrs}
        self.elements.append((tag, d))
        if d.get("id"):
            self.ids.add(d["id"])
        classes = d.get("class", "").split()
        if tag == "a" and "skip" in classes:
            self.skip_links.append(d)
        if tag == "main":
            self.mains.append(d)
        if tag == "nav" and "top" in classes:
            self.top_navs.append(d)


def check_static() -> list[str]:
    errs: list[str] = []

    src_rows = json.loads((RESULTS / "errors.json").read_text(encoding="utf-8"))
    site_rows = json.loads((DOCS / "data" / "errors.json").read_text(encoding="utf-8"))
    summary = json.loads((DOCS / "data" / "summary.json").read_text(encoding="utf-8"))
    explore_js = (DOCS / "assets" / "explore.js").read_text(encoding="utf-8")

    if len(src_rows) != len(site_rows):
        errs.append(f"row count mismatch: results={len(src_rows)} docs={len(site_rows)}")

    site_by_id: dict[str, dict] = {}
    for row in site_rows:
        rid = row.get("id", "")
        if not rid:
            errs.append("empty id in docs/data/errors.json")
            continue
        if rid in site_by_id:
            errs.append(f"duplicate id in docs/data/errors.json: {rid}")
        site_by_id[rid] = row

    decree_count = 0
    for src in src_rows:
        rid = src["id"]
        site = site_by_id.get(rid)
        if site is None:
            errs.append(f"missing id in docs/data/errors.json: {rid}")
            continue
        if src.get("decree_quote"):
            decree_count += 1
            if site.get("decree_quote") != src["decree_quote"]:
                errs.append(f"decree_quote missing or changed for {rid}")
        if src.get("saving_clause") and site.get("saving_clause") != src["saving_clause"]:
            errs.append(f"saving_clause missing or changed for {rid}")

    ref_date = str(summary.get("refs", {}).get("ref_date", ""))
    if not re.fullmatch(r"\d{8}", ref_date):
        errs.append(f"invalid refs.ref_date in docs/data/summary.json: {ref_date!r}")

    if "/^[A-Z]\\d{5}$/" in explore_js:
        errs.append("legacy ^[A-Z]\\d{5}$ ID regex still present in explore.js")

    m_th = re.search(r"function theoremUrl\(th\)\{\s*const m = String\(th \|\| \"\"\)\.match\(/(.+?)/\);", explore_js)
    if not m_th:
        errs.append("could not locate theoremUrl regex in explore.js")
        th_re = None
    else:
        th_re = re.compile(m_th.group(1))

    theorem_count = 0
    if th_re:
        for row in site_rows:
            th = row.get("theorem")
            if not th:
                continue
            theorem_count += 1
            m = th_re.match(th)
            if not m:
                errs.append(f"theorem not matched by theoremUrl: {row['id']} -> {th}")
                continue
            lean_file = ROOT / "KrLaw" / (m.group(1).replace(".", "/") + ".lean")
            if not lean_file.is_file():
                errs.append(f"mapped Lean file does not exist: {th} -> {lean_file}")

    kinds_in_data = {row["kind"] for row in site_rows if row.get("kind")}
    for kind in sorted(kinds_in_data):
        if f"{kind}:" not in explore_js:
            errs.append(f"kind missing from KIND map in explore.js: {kind}")
        if f'"{kind}"' not in explore_js:
            errs.append(f"kind missing from ORDER_KIND_BY_FAMILY in explore.js: {kind}")

    for page in PAGES:
        path = DOCS / page
        if not path.is_file():
            errs.append(f"missing HTML page: {page}")
            continue
        inspector = PageInspector()
        inspector.feed(path.read_text(encoding="utf-8"))

        if not any(a.get("href") == "#main" for a in inspector.skip_links):
            errs.append(f"{page}: missing skip link to #main")
        if len(inspector.mains) != 1 or inspector.mains[0].get("id") != "main":
            errs.append(f"{page}: expected exactly one <main id='main'>")
        if not inspector.top_navs or not inspector.top_navs[0].get("aria-label"):
            errs.append(f"{page}: top <nav> missing aria-label")

        for tag, attrs in inspector.elements:
            for attr in ("href", "src"):
                val = attrs.get(attr, "")
                if not val or val.startswith(("http://", "https://", "mailto:", "javascript:")):
                    continue
                if val.startswith("#"):
                    anchor = unquote(val[1:])
                    if anchor and anchor not in inspector.ids:
                        errs.append(f"{page}: broken in-page anchor #{anchor}")
                    continue
                target_path, _, frag = val.partition("#")
                if target_path in ("./", "."):
                    target_path = "index.html"
                resolved = (DOCS / target_path).resolve()
                if not resolved.exists():
                    errs.append(f"{page}: missing local target {val}")
                if target_path == "explore.html" and frag:
                    item_id = unquote(frag)
                    if item_id not in site_by_id:
                        errs.append(f"{page}: explore link references unknown ID #{item_id}")

        if page == "explore.html":
            by_id = {d["id"]: (t, d) for t, d in inspector.elements if d.get("id")}
            for gid in ("fg-grade", "fg-family", "fg-basis"):
                entry = by_id.get(gid)
                if not entry:
                    errs.append(f"explore.html: missing #{gid}")
                    continue
                _, d = entry
                if d.get("role") != "group":
                    errs.append(f"explore.html: #{gid} missing role='group'")
                lbl = d.get("aria-labelledby", "")
                if not lbl or lbl not in inspector.ids:
                    errs.append(f"explore.html: #{gid} missing valid aria-labelledby")
            for req_id in ("q", "f-kind", "reset", "count", "live"):
                if req_id not in by_id:
                    errs.append(f"explore.html: missing #{req_id}")
            for live_id in ("count", "live"):
                entry = by_id.get(live_id)
                if entry and entry[1].get("aria-live") != "polite":
                    errs.append(f"explore.html: #{live_id} missing aria-live='polite'")

    if not errs:
        print(
            f"static ok: {len(site_rows)} items, {decree_count} decree_quote, "
            f"{theorem_count} theorem links, {len(PAGES)} HTML pages"
        )
    return errs


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    delay_errors_gate: threading.Event | None = None
    delay_errors_reached: threading.Event | None = None

    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] == "/data/errors.json" and self.delay_errors_gate is not None:
            if self.delay_errors_reached is not None:
                self.delay_errors_reached.set()
            self.delay_errors_gate.wait(timeout=5)
        try:
            super().do_GET()
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            return

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def run_browser_tests() -> list[str]:
    from playwright.sync_api import sync_playwright

    errs: list[str] = []
    summary = json.loads((DOCS / "data" / "summary.json").read_text(encoding="utf-8"))
    ref_raw = str(summary["refs"]["ref_date"])
    expected_ref_date = f"{ref_raw[:4]}.{ref_raw[4:6]}.{ref_raw[6:8]}"

    handler = functools.partial(QuietHandler, directory=str(DOCS))
    httpd = ThreadedHTTPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            page = context.new_page()

            def block_external(route):
                if route.request.url.startswith(base):
                    route.continue_()
                else:
                    route.abort()

            context.route("**/*", block_external)
            console_errors: list[str] = []
            page.on("pageerror", lambda e: console_errors.append(f"pageerror: {e}"))

            # 1) All 5 pages load, skip link focuses #main via keyboard
            for html_page in PAGES:
                page.goto(f"{base}/{html_page}", wait_until="domcontentloaded")
                page.keyboard.press("Tab")
                active = page.evaluate("() => ({cls: document.activeElement?.className, href: document.activeElement?.getAttribute('href')})")
                if active.get("cls") != "skip" or active.get("href") != "#main":
                    errs.append(f"{html_page}: first Tab focus expected .skip -> #main, got {active}")
                page.keyboard.press("Enter")
                if not page.url.endswith("#main"):
                    errs.append(f"{html_page}: skip link did not navigate to #main ({page.url})")
                focused_after = page.evaluate("() => document.activeElement?.id")
                if focused_after != "main":
                    errs.append(f"{html_page}: skip link Enter did not focus #main (got {focused_after!r})")

            # 2) Direct entry on legacy IDs (3 kinds), new IDs (6 kinds), candidate ID, and decree_quote item
            test_ids = [
                ("K00029", None),
                ("I00022", None),
                ("R01198", None),
                ("D0173fcd08374bc18", None),
                ("H1480768448dba40c", None),
                ("C151843-01", None),
                ("Z001596-5-85", None),
                ("M00a81c83134183", "https://github.com/CodeBBakGoSu/krlaw/blob/main/KrLaw/Gen/Numbering.lean"),
                ("TF22113b095609f33a", None),
                ("T00001", None),
                ("R00044", "decree_quote"),
            ]
            for item_id, extra in test_ids:
                page.goto(f"{base}/explore.html#{item_id}", wait_until="domcontentloaded")
                page.wait_for_selector(f"article.item#{item_id}")
                count = page.locator("article.item").count()
                if count != 1:
                    errs.append(f"direct #{item_id}: expected 1 item, got {count}")
                is_open = page.locator(f"article.item#{item_id} details").get_attribute("open")
                if is_open is None:
                    errs.append(f"direct #{item_id}: details should be open")
                if extra == "decree_quote":
                    txt = page.locator(f"article.item#{item_id}").inner_text()
                    if "시행령·시행규칙 근거" not in txt or "20만제곱미터" not in txt:
                        errs.append(f"direct #{item_id}: decree_quote not rendered")
                elif extra:
                    href = page.locator(f"article.item#{item_id} dl a").get_attribute("href")
                    if href != extra:
                        errs.append(f"direct #{item_id}: theorem href {href!r} != {extra!r}")

            # 3) Query + hash conflict resolution & filter transition from focus mode
            page.goto(f"{base}/explore.html?q=간통#D0173fcd08374bc18", wait_until="domcontentloaded")
            page.wait_for_selector("article.item#D0173fcd08374bc18")
            if not page.url.endswith("/explore.html#D0173fcd08374bc18"):
                errs.append(f"query+hash conflict did not normalize URL: {page.url}")

            page.click("#fg-family button[data-k='logic']")
            if page.input_value("#q") != "":
                errs.append("switching filter from focusId did not clear #q")
            if page.locator("article.item").count() == 0:
                errs.append("switching to logic family from focusId produced 0 items")

            # 4) Filter + kind select + Back + Forward restoration
            page.goto(f"{base}/explore.html", wait_until="domcontentloaded")
            page.wait_for_selector("article.item")
            page.click("#fg-family button[data-k='logic']")
            page.select_option("#f-kind", "contradiction")
            page.wait_for_function("() => location.search.includes('family=logic') && location.search.includes('kind=contradiction')")
            filtered_count = page.locator("article.item").count()
            if filtered_count < 1:
                errs.append("logic + contradiction filter returned 0 items")
            first_id = page.locator("article.item").first.get_attribute("id")
            page.locator(f"article.item#{first_id} a.id").click()
            page.wait_for_function(f"() => location.hash === '#{first_id}'")
            if page.locator("article.item").count() != 1:
                errs.append(f"clicking #{first_id} did not isolate item")
            page.go_back()
            page.wait_for_function("() => !location.hash && location.search.includes('kind=contradiction')")
            if page.input_value("#f-kind") != "contradiction":
                errs.append("Back did not restore #f-kind=contradiction")
            if page.locator("#fg-family button[data-k='logic']").get_attribute("aria-pressed") != "true":
                errs.append("Back did not restore logic family toggle")
            if page.locator("article.item").count() != filtered_count:
                errs.append("Back did not restore filtered item count")
            page.go_forward()
            page.wait_for_function(f"() => location.hash === '#{first_id}'")
            if page.locator("article.item").count() != 1:
                errs.append("Forward did not re-isolate item")
            if page.locator(f"article.item#{first_id} details").get_attribute("open") is None:
                errs.append("Forward did not re-open focused item details")
            if "focused" not in (page.locator(f"article.item#{first_id}").get_attribute("class") or ""):
                errs.append("Forward did not restore .focused class")

            # 4b) Navigate from second paginated batch ("더 보기") -> Back preserves shown count & focuses originating link
            page.goto(f"{base}/explore.html?family=reference", wait_until="domcontentloaded")
            page.wait_for_selector("article.item")
            page.click("#more")
            page.wait_for_function("() => document.querySelectorAll('article.item').length > 40")
            second_batch_id = page.locator("article.item").nth(45).get_attribute("id")
            page.locator(f"article.item#{second_batch_id} a.id").click()
            page.wait_for_function(f"() => location.hash === '#{second_batch_id}'")
            page.go_back()
            page.wait_for_function(f"() => !location.hash && !!document.getElementById('{second_batch_id}')")
            if page.locator("article.item").count() <= 40:
                errs.append("Back from second batch did not preserve expanded result count")
            returned_focus = page.evaluate("() => ({tag: document.activeElement?.tagName, href: document.activeElement?.getAttribute('href')})")
            if returned_focus.get("tag") != "A" or returned_focus.get("href") != f"#{second_batch_id}":
                errs.append(f"Back from second batch did not focus originating link #{second_batch_id}: {returned_focus}")

            # 4c) Navigate to a new-format ID from filtered list and press Back
            page.goto(f"{base}/explore.html?kind=heldUnconstitutional", wait_until="domcontentloaded")
            page.wait_for_selector("article.item")
            new_id = page.locator("article.item").first.get_attribute("id")
            if not new_id or not new_id.startswith("C"):
                errs.append(f"expected C-prefix ID for heldUnconstitutional, got {new_id!r}")
            else:
                page.locator(f"article.item#{new_id} a.id").click()
                page.wait_for_function(f"() => location.hash === '#{new_id}'")
                page.go_back()
                page.wait_for_function("() => !location.hash && location.search.includes('kind=heldUnconstitutional')")
                if page.input_value("#f-kind") != "heldUnconstitutional":
                    errs.append("Back from new-format ID did not restore #f-kind=heldUnconstitutional")

            # 4d) Pending search debounce must be cancelled when clicking an item link,
            #     and preserved when toggling a filter within the debounce window
            page.goto(f"{base}/explore.html", wait_until="domcontentloaded")
            page.wait_for_selector("article.item")
            visible_id = page.locator("article.item").first.get_attribute("id")
            page.locator("#q").fill("형법")
            page.locator(f"article.item#{visible_id} a.id").click()
            page.wait_for_timeout(260)
            if not page.url.endswith(f"/explore.html#{visible_id}"):
                errs.append(f"pending search timer overrode item navigation URL: {page.url}")
            if page.locator("article.item").count() != 1:
                errs.append("pending search timer undid item isolation")
            if page.locator(f"article.item#{visible_id} details").get_attribute("open") is None:
                errs.append("pending search timer closed item details")

            page.goto(f"{base}/explore.html", wait_until="domcontentloaded")
            page.wait_for_selector("article.item")
            page.locator("#q").focus()
            page.keyboard.type("K00029")
            page.click("#fg-grade button[data-k='probable']")
            page.wait_for_timeout(220)
            if "q=K00029" not in page.url or page.locator("article.item").count() != 1:
                errs.append(f"quick filter toggle dropped pending search: url={page.url} count={page.locator('article.item').count()}")

            # Ctrl-clicking an item link opens a new tab without cancelling pending search in the original tab
            page.goto(f"{base}/explore.html", wait_until="domcontentloaded")
            page.wait_for_selector("article.item")
            first_ctrl_id = page.locator("article.item").first.get_attribute("id")
            page.locator("#q").fill("K00029")
            mod_key = "Meta" if sys.platform == "darwin" else "Control"
            with context.expect_page() as popup_info:
                page.locator(f"article.item#{first_ctrl_id} a.id").click(modifiers=[mod_key])
            popup = popup_info.value
            popup.close()
            page.wait_for_timeout(240)
            if "q=K00029" not in page.url or page.locator("article.item").count() != 1:
                errs.append(f"Ctrl-click cancelled pending search in original tab: url={page.url} count={page.locator('article.item').count()}")

            # 4e) Back restores pagination and focus even when Reset gave both entries the same URL
            page.goto(f"{base}/explore.html", wait_until="domcontentloaded")
            page.wait_for_selector("article.item")
            page.click("#more")
            page.wait_for_function("() => document.querySelectorAll('article.item').length > 40")
            card46_id = page.locator("article.item").nth(45).get_attribute("id")
            page.locator(f"article.item#{card46_id} a.id").click()
            page.wait_for_function(f"() => location.hash === '#{card46_id}'")
            page.click("#reset")
            page.wait_for_function("() => !location.hash && !location.search")
            page.go_back()
            page.wait_for_function(f"() => document.querySelectorAll('article.item').length > 40 && !!document.getElementById('{card46_id}')")
            same_url_focus = page.evaluate("() => ({tag: document.activeElement?.tagName, href: document.activeElement?.getAttribute('href')})")
            if same_url_focus.get("tag") != "A" or same_url_focus.get("href") != f"#{card46_id}":
                errs.append(f"same-URL Back after Reset did not restore focus to #{card46_id}: {same_url_focus}")

            # 4f) Prototype property names in URL params (?kind=constructor, ?grade=toString) preserve defaults
            page.goto(f"{base}/explore.html?kind=constructor&grade=toString", wait_until="domcontentloaded")
            page.wait_for_selector("article.item")
            if page.input_value("#f-kind") != "":
                errs.append("invalid ?kind=constructor was accepted")
            default_total = summary["by_grade"]["certain"] + summary["by_grade"]["probable"]
            count_invalid = page.locator("#count").inner_text()
            if f"{default_total:,}건" not in count_invalid:
                errs.append(f"invalid ?grade=toString did not preserve default grades ({default_total:,}건): {count_invalid!r}")

            # 5) Reset button restores defaults and focuses #q
            page.goto(f"{base}/explore.html?family=logic&kind=contradiction", wait_until="domcontentloaded")
            page.wait_for_selector("article.item")
            page.click("#reset")
            page.wait_for_function("() => !location.search && !location.hash")
            if page.input_value("#f-kind") != "" or not page.locator("#reset").is_disabled():
                errs.append("Reset did not restore default filter state")
            if page.evaluate("() => document.activeElement?.id") != "q":
                errs.append("Reset did not return focus to #q")

            # 6) Keyboard search + citation copy (clipboard success & live announcement)
            page.evaluate("""() => {
              window.__copied = [];
              Object.defineProperty(navigator, 'clipboard', {
                configurable: true,
                value: { writeText: async (t) => { window.__copied.push(t); } }
              });
            }""")
            page.keyboard.type("K00029")
            page.wait_for_selector("article.item#K00029")
            cite_btn = page.locator("article.item#K00029 button[data-copy='cite']")
            cite_btn.focus()
            page.keyboard.press("Enter")
            page.wait_for_function("() => window.__copied.length === 1")
            copied = page.evaluate("() => window.__copied[0]")
            for token in ("형사소송법", "제229조", "K00029", expected_ref_date, "law.go.kr", "#K00029", "https://github.com/CodeBBakGoSu/krlaw"):
                if token not in copied:
                    errs.append(f"copied citation missing {token!r}: {copied!r}")
            page.wait_for_function("() => document.getElementById('live')?.textContent?.includes('K00029')")
            link_btn = page.locator("article.item#K00029 button[data-copy='link']")
            link_btn.click()
            page.wait_for_function("() => window.__copied.length === 2")
            copied_link = page.evaluate("() => window.__copied[1]")
            if not copied_link.endswith("/explore.html#K00029"):
                errs.append(f"copied permalink unexpected: {copied_link!r}")

            # 7) Clipboard restricted fallback shows selectable textarea and restores focus on close
            page.evaluate("""() => {
              Object.defineProperty(navigator, 'clipboard', {
                configurable: true,
                value: { writeText: async () => { throw new Error('denied'); } }
              });
            }""")
            cite_btn.click()
            fb = page.locator("article.item#K00029 .cite-fallback textarea.cite-text")
            fb.wait_for(state="visible")
            fb_val = fb.input_value()
            if "K00029" not in fb_val or expected_ref_date not in fb_val:
                errs.append(f"fallback citation textarea content invalid: {fb_val!r}")
            if page.evaluate("() => document.activeElement?.className") != "cite-text":
                errs.append("fallback textarea was not focused")
            page.locator("article.item#K00029 .fb-close").click()
            if page.locator("article.item#K00029 .cite-fallback").count() != 0:
                errs.append("fallback box did not close")
            if page.evaluate("() => document.activeElement?.dataset?.copy") != "cite":
                errs.append("closing fallback box did not restore focus to copy button")

            # 8) Early filter click while errors.json is still loading preserves incoming URL filters
            page2 = context.new_page()
            page2.on("pageerror", lambda e: console_errors.append(f"page2 error: {e}"))
            release_errors = threading.Event()
            errors_reached = threading.Event()
            QuietHandler.delay_errors_gate = release_errors
            QuietHandler.delay_errors_reached = errors_reached
            try:
                page2.goto(f"{base}/explore.html?family=logic", wait_until="domcontentloaded")
                errors_reached.wait(timeout=3)
                page2.click("#fg-basis button[data-k='proved']")
                release_errors.set()
                page2.wait_for_selector("article.item")
                page2.wait_for_function("() => location.search.includes('family=logic') && location.search.includes('basis=proved')")
                count_text = page2.locator("#count").inner_text()
                if "41건" not in count_text:
                    errs.append(f"early click during loading lost incoming URL filter: {count_text!r}")
            finally:
                release_errors.set()
                QuietHandler.delay_errors_gate = None
                QuietHandler.delay_errors_reached = None
                page2.close()

            # 8b) Searching from a shared item (even with query filters in URL) while loading matches post-load behavior
            page2b = context.new_page()
            page2b.on("pageerror", lambda e: console_errors.append(f"page2b error: {e}"))
            release_errors2 = threading.Event()
            errors_reached2 = threading.Event()
            QuietHandler.delay_errors_gate = release_errors2
            QuietHandler.delay_errors_reached = errors_reached2
            try:
                page2b.goto(f"{base}/explore.html?family=logic#R00044", wait_until="domcontentloaded")
                errors_reached2.wait(timeout=3)
                page2b.locator("#q").fill("T00001")
                release_errors2.set()
                page2b.wait_for_selector("article.item#T00001")
                if page2b.locator("article.item").count() != 1:
                    errs.append("early search for candidate from filtered shared item did not return 1 item")
            finally:
                release_errors2.set()
                QuietHandler.delay_errors_gate = None
                QuietHandler.delay_errors_reached = None
                page2b.close()

            # 9) summary.json 503 or impossible calendar date omits date from citation copy
            for mode, route_fn in [
                ("503", lambda route: route.fulfill(status=503, body="Service Unavailable")),
                ("bad-date", lambda route: route.fulfill(status=200, content_type="application/json", body='{"refs":{"ref_date":"20260231"}}')),
            ]:
                page3 = context.new_page()
                page3.on("pageerror", lambda e: console_errors.append(f"page3({mode}) error: {e}"))
                page3.route("**/data/summary.json", route_fn)
                page3.goto(f"{base}/explore.html#K00029", wait_until="domcontentloaded")
                page3.wait_for_selector("article.item#K00029")
                page3.evaluate("""() => {
                  window.__copied = [];
                  Object.defineProperty(navigator, 'clipboard', {
                    configurable: true,
                    value: { writeText: async (t) => { window.__copied.push(t); } }
                  });
                }""")
                page3.locator("article.item#K00029 button[data-copy='cite']").click()
                page3.wait_for_function("() => window.__copied.length === 1")
                copied_no_date = page3.evaluate("() => window.__copied[0]")
                if "기준일" in copied_no_date:
                    errs.append(f"citation included date under {mode}: {copied_no_date!r}")
                page3.close()

            # 10) Mobile viewport (414x844): no horizontal overflow & shared item heading is visible below sticky header
            page.set_viewport_size({"width": 414, "height": 844})
            page.goto(f"{base}/explore.html#R00044", wait_until="domcontentloaded")
            page.wait_for_selector("article.item#R00044")
            overflow = page.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth")
            if overflow:
                errs.append("mobile viewport (414px) has horizontal overflow on explore.html")
            vis = page.evaluate("""() => {
              const nav = document.querySelector('nav.top').getBoundingClientRect();
              const controls = document.querySelector('.controls');
              const cRect = controls.getBoundingClientRect();
              const stickyBottom = getComputedStyle(controls).position === 'sticky' ? Math.max(nav.bottom, cRect.bottom) : nav.bottom;
              const h = document.querySelector('article.item#R00044 .where').getBoundingClientRect();
              return {stickyBottom, headingTop: h.top, headingBottom: h.bottom, vh: window.innerHeight};
            }""")
            if vis["headingTop"] < vis["stickyBottom"] - 1 or vis["headingBottom"] > vis["vh"]:
                errs.append(f"mobile shared item heading obscured by sticky header: {vis}")

            if console_errors:
                errs.extend(console_errors)

            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    if not errs:
        print(
            f"browser ok: {len(PAGES)} pages, {len(test_ids)} direct IDs, Back/Forward & pagination restore, "
            "early-click race, debounce cancel, 503 date omission, invalid params, clipboard & fallback, mobile"
        )
    return errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true", help="also run Playwright browser checks")
    args = ap.parse_args()

    errs = check_static()
    if args.browser:
        errs.extend(run_browser_tests())

    if errs:
        for e in errs:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
