"""Compare the original and bound dashboards in the same disposable HA frontend."""
import json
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
            frame.get_by_text("Editoren er låst", exact=False).wait_for()
            page.set_viewport_size({"width": 390 if width == 1440 else 1440, "height": 960})
            frame.locator("main").wait_for(state="hidden")
        else:
            frame.get_by_text("9 t 45 min", exact=True).first.wait_for()
            frame.locator('[data-a="time:02_09"]').click()
            frame.locator('[data-a="increment:02_09"]:visible').click()
            if width < 1021:
                frame.locator('[data-a="closepanel"]:visible').first.click()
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
        page.get_by_text(marker, exact=False).first.wait_for(state="visible")
        if stage == "active":
            page.get_by_text("Fyll meskevann", exact=False).first.wait_for(state="visible")
            page.get_by_text("Aktive timere", exact=False).first.wait_for(state="visible")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(500)
        assert page.locator("hui-error-card").count() == 0
        cards = page.locator("hui-masonry-view").first
        # Increase only height so the sticky HA toolbar does not cover the top
        # row when Playwright scrolls tall masonry layouts into view.
        height = int(cards.bounding_box()["height"]) + 150
        page.set_viewport_size({"width": width, "height": max(height, 960)})
        page.wait_for_timeout(400)
        assert not page.get_by_text("Bekreft ny HTTP-serverkonfigurasjon", exact=True).count()
        if stage == "active":
            print("Active column count", route, width, cards.evaluate(
                "el => Array.from(el.shadowRoot.querySelectorAll('#columns > .column'))"
                ".filter(col => col.getBoundingClientRect().width > 0).length"), flush=True)
        return cards.screenshot(path=path, animations="disabled")
    except Exception as exc:
        print(type(exc).__name__, str(exc).splitlines()[0][:130], flush=True)
        page.screenshot(path=path, animations="disabled")
        print("Failed view", stage, view, width, route, flush=True)
        return None
    finally:
        page.close()


def main():
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory() as folder, sync_playwright() as playwright:
        proc = subprocess.Popen(["docker", "run", "--rm", "--network", "host", "--entrypoint", "python3",
            "-v", f"{Path('dist').resolve()}:/trial:ro", "-v", f"{folder}:/screen",
            "ghcr.io/home-assistant/home-assistant:2026.12.2", "-I", "-B", "-u", "/trial/ha_trial.py"])
        try:
            browser = playwright.chromium.launch()
            differences = []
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
                    screenshots = [capture(browser, auth, route, view, marker, width, stage)
                                   for route in (DOMAIN, "brygging-original")]
                    if None in screenshots:
                        differences.append((stage, view, width, "missing"))
                        break
                    match = screenshots[0] == screenshots[1]
                    print("HA Lovelace", stage, view, width, "identical PNG" if match else "different PNG", flush=True)
                    if not match:
                        differences.append((stage, view, width))
                for width in (1440, 390):
                    check_editor(browser, auth, width, stage)
                signal.with_suffix(".done").touch()
            browser.close()
            if proc.wait(timeout=60):
                raise RuntimeError("HA trial failed")
            assert not differences, differences
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)


if __name__ == "__main__":
    main()
