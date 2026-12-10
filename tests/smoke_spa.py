#!/usr/bin/env python3
"""End-to-end smoke test of the built SPA (docs/index.html + docs/wines.json).

Gate for shipping app data from CI. docs/index.html and docs/wines.json are
coupled: a format mismatch between them caused the Sep 5-21 2026 outage. This
loads the pair in headless Chromium the way a visitor does and checks that
the app renders the same number of wines that wines.json contains.

Exit 0 = safe to ship both files together. Exit 1 = ship neither.
Requires: pip install playwright && python -m playwright install --with-deps chromium
"""
import functools
import http.server
import json
import re
import sys
import threading
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def main():
    try:
        data = json.load(open(DOCS / "wines.json"))
        wines = data["wines"] if isinstance(data, dict) else data
    except Exception as e:
        print(f"SPA SMOKE TEST FAILED:\n  wines.json unreadable: {e}")
        return 1
    expected = sum(1 for w in wines if not w.get("unrated"))

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(DOCS))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/"

    from playwright.sync_api import sync_playwright
    failures, page_errors = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})  # phone: most traffic is mobile
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        page.goto(url, wait_until="networkidle")
        gate = page.get_by_text("Ja, jag är över 25")
        if gate.count():
            gate.first.click()
        try:
            page.wait_for_function(
                "() => /\\d+ viner · Data från/.test(document.body.innerText)", timeout=20000)
        except Exception:
            failures.append("app never rendered its wine count (data did not load)")
        text = page.inner_text("body")
        browser.close()
    server.shutdown()

    m = re.search(r"(\d+) viner · Data från", text)
    if m and int(m.group(1)) != expected:
        failures.append(f"app shows {m.group(1)} wines, wines.json has {expected} scored")
    # Real wine cards show "<price> kr" and a 0-100 score; static copy alone never has 10 prices
    if len(re.findall(r"\b\d{2,6}\s?kr\b", text)) < 10:
        failures.append("wine prices not rendered on cards")
    if page_errors:
        failures.append(f"JavaScript errors: {page_errors[:3]}")

    if failures:
        print("SPA SMOKE TEST FAILED:\n  " + "\n  ".join(failures))
        return 1
    print(f"SPA smoke test OK: {expected} wines rendered, prices visible, no JS errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
