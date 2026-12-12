"""Print poster/poster.html to a 36 x 24 in PDF and a PNG preview, with Playwright's Chromium.

Usage (project root): .venv/bin/python scripts/render_poster.py
"""
import glob
import os
import pathlib

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    try:
        b = p.chromium.launch()
    except Exception:  # browser build newer than the one installed: use any installed Chromium
        exe = sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux64/chrome")))[-1]
        b = p.chromium.launch(executable_path=exe)
    for src in sorted(pathlib.Path("poster").glob("poster*.html")):
        pg = b.new_page(viewport={"width": 3456, "height": 2304})
        pg.goto(src.resolve().as_uri(), wait_until="networkidle")
        pg.evaluate("document.fonts.ready")
        # how much room each column has left; a negative number means it spills
        free = pg.evaluate("""() => [...document.querySelectorAll('.col')].map(c =>
            Math.round(c.getBoundingClientRect().bottom - parseFloat(getComputedStyle(c).paddingBottom)
                       - c.lastElementChild.getBoundingClientRect().bottom))""")
        wide = pg.evaluate("document.documentElement.scrollWidth")
        print(src.name, "free px per column:", free, "" if wide <= 3456 else f"(page is {wide}px wide)")
        pg.pdf(path=str(src.with_suffix(".pdf")), width="36in", height="24in", print_background=True)
        pg.screenshot(path=str(src.with_suffix(".png")), full_page=False)
        pg.close()
    b.close()
