"""Smoke-test the production build with python3 tests/viewer.py."""

import functools
import http.server
import shutil
import threading
from playwright.sync_api import sync_playwright


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(
    ("127.0.0.1", 0), functools.partial(Handler, directory="viewer/dist")
)
threading.Thread(target=server.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(
        executable_path=shutil.which("chromium-headless-shell")
        or shutil.which("chromium"),
        args=["--no-sandbox", "--disable-dev-shm-usage"],
    )
    for width, height in [(1440, 980), (390, 844), (320, 740)]:
        page = b.new_page(viewport={"width": width, "height": height})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(f"http://127.0.0.1:{server.server_port}/")
        page.wait_for_selector(".median")
        page.evaluate("document.fonts.ready")
        assert page.locator(".median").count() == 7
        assert page.evaluate(
            "document.querySelector('canvas').getContext('2d').getImageData(0,0,1010,444).data.some(x=>x>0)"
        )
        page.screenshot(path=f"build/view-{width}.png")
        page.locator("summary.row").first.click()
        assert page.locator(".trials").first.is_visible()

        def click(which):
            page.locator(which).click(timeout=5000)
            assert page.evaluate(
                "document.documentElement.scrollWidth<=window.innerWidth"
            ), which

        for i in range(6):
            click(f'[data-group="{i}"]')
            for sel in ("case", "metric", "phase"):
                for item in page.locator("[data-" + sel + "]").all():
                    click(
                        "[data-" + sel + '="' + item.get_attribute("data-" + sel) + '"]'
                    )
        click('[data-page="Findings"]')
        assert page.locator("aside").count() == 5
        click('[data-page="Method"]')
        assert page.locator(".downloads a").count() == 5
        with page.expect_download() as d:
            page.locator(".downloads a").first.click()
        assert d.value.suggested_filename.endswith(".json")
        click('[data-page="Results"]')
        assert not errors, errors
        print("passed", width, flush=True)
        page.close()
    b.close()
server.shutdown()
