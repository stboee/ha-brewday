"""Check all three views in the same disposable HA frontend."""
import json
import sys
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:18123"
DOMAIN = "bryggedagsassistent"
OUT = Path("evidence")
VIEWS = {"bryggedag": "Start bryggedag", "teknisk": "Systemkontroll"}


def check_editor(browser, auth, width, stage):
    page = browser.new_page(viewport={"width": width, "height": 960}, locale="nb-NO")
    page.set_default_timeout(14000)
    errors = []
    page.on("pageerror", lambda error: errors.append(error.stack) if "/brewday-assets/" in (error.stack or "") else None)
    page.add_init_script("localStorage.setItem('hassTokens',JSON.stringify(" + json.dumps(auth) + "));")
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(BASE + "/") else r.abort())
    try:
        page.goto(f"{BASE}/{DOMAIN}/templateeditor", wait_until="domcontentloaded")
        source = page.get_by_role("link", name="Kildekode og lisens")
        source.wait_for()
        build = json.loads(Path("dist/build.json").read_bytes())
        ref = "main" if "a" in build["version"] else "v" + build["version"]
        assert source.get_attribute("href") == f"https://github.com/stboee/ha-brewday/tree/{ref}"
        frame = page.frame_locator("iframe[title*='Templateeditor']")
        if stage == "active":
            frame.get_by_text("Biblioteket er skrivebeskyttet", exact=False).wait_for()
            page.set_viewport_size({"width": 390 if width == 1440 else 1440, "height": 960})
            frame.locator(".libItem").first.wait_for()
            assert frame.locator('[data-a="libNew"]').first.is_disabled()
        else:
            frame.locator('[data-a^="libOpen:"]').first.click()
            frame.locator('[data-a="fold:02"]').click()
            frame.get_by_text("9 t 45 min", exact=True).first.wait_for()
            frame.locator('.when[data-a="time:02_09"]').click()
            frame.locator('[data-a="increment:02_09"]:visible').click()
            frame.get_by_text("9 t 46 min", exact=True).first.wait_for()
            frame.locator('[data-a="undo"]').click()
            frame.get_by_text("9 t 45 min", exact=True).first.wait_for()
            frame.locator('[data-a="tab:timers"]').click()
            frame.locator('[data-a="foldTimer:timer_03"]').click()
            frame.locator(".previewSlot").get_by_text("Bitterhumle", exact=False).first.wait_for()
        assert not errors, errors
        print("Editor", stage, width, "OK", flush=True)
    finally:
        page.screenshot(path=OUT / f"{stage}-editor-{width}.png", animations="disabled")
        page.close()



def capture(browser, auth, route, view, marker, width, stage):
    page = browser.new_page(viewport={"width": width, "height": 960}, locale="nb-NO", timezone_id="Europe/Oslo")
    page.set_default_timeout(12000)
    page.add_init_script("localStorage.setItem('hassTokens',JSON.stringify(" + json.dumps(auth) + "));")
    if width == 1536:
        # A second desktop case uses the built-in HA preference in this disposable page only.
        page.add_init_script("localStorage.setItem('dockedSidebar',JSON.stringify('always_hidden'));")
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(BASE + "/") else r.abort())
    path = OUT / f"{stage}-{view}-{width}-{route}.png"
    try:
        page.goto(f"{BASE}/{route}/{view}", wait_until="domcontentloaded")
        frame = page.frame_locator("iframe[title*='Brew Day Assistant']").first
        frame.get_by_text(marker, exact=False).first.wait_for()
        if view == "teknisk":
            frame.locator(".checkline").first.click()
            frame.locator(".explanation").first.wait_for()
        elif stage == "active":
            frame.get_by_text("Fyll meskevann", exact=False).first.wait_for()
            frame.get_by_text("Aktive timere", exact=False).first.wait_for()
            assert frame.locator("#timeline .mins i").count() == 15
            wide = frame.locator("html").evaluate("el=>el.clientWidth>=951")
            assert frame.locator(".workHead .slotBlank:visible").count() == (1 if wide else 0)
            assert frame.locator(".reportRow .slotBlank:visible").count() == 1
        else:
            frame.locator('[data-a="start"]:enabled').wait_for()
        assert frame.locator("html").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        assert not page.locator("hui-error-card").count()
        print("HA Lovelace", stage, view, width, "OK", flush=True)
    finally:
        page.screenshot(path=path, animations="disabled")
        page.close()


def main():
    OUT.mkdir(exist_ok=True)
    subprocess.run([sys.executable, "-B", "tests/browser_archive.py"], check=True)
    with TemporaryDirectory() as folder, sync_playwright() as playwright:
        proc = subprocess.Popen(["docker", "run", "--rm", "--network", "host", "--entrypoint", "python3",
            "-v", f"{Path('dist').resolve()}:/trial:ro", "-v", f"{folder}:/screen",
            "ghcr.io/home-assistant/home-assistant:2026.12.2", "-I", "-B", "-u", "/trial/ha_trial.py"])
        try:
            browser = playwright.chromium.launch()
            for stage in ("edit", "active"):
                signal = Path(folder) / stage
                deadline = time.monotonic() + 220
                while not signal.exists() or not signal.stat().st_size:
                    if proc.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError("HA did not reach " + stage)
                    time.sleep(.25)
                auth = dict(hassUrl=BASE, access_token=signal.read_text(), expires_in=600,
                            expires=int(time.time() * 1000) + 600000, token_type="Bearer")
                cases = [(view, marker, 1440) for view, marker in VIEWS.items()] if stage == "edit" else [
                    ("bryggedag", "Innmesk", width) for width in (1800, 1536, 1440, 768, 390)]
                for view, marker, width in cases:
                    capture(browser, auth, DOMAIN, view, marker, width, stage)
                for width in (1440, 390):
                    check_editor(browser, auth, width, stage)
                signal.with_suffix(".done").touch()
            browser.close()
            if proc.wait(timeout=60):
                raise RuntimeError("HA trial failed")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)


if __name__ == "__main__":
    main()
