"""Chromium against the real P1a service. In-page HA boundary, no network or user HA."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright, expect

from test_runtime import HERE, ROOT, Service, NOW

HARNESS = """
let subscription;
const panel = document.createElement("brewday-panel");
document.body.append(panel);
const rpc = async (op,data) => {
  const out = await invoke(op,data??null);
  if (subscription && ["start","publish","command","inspect"].includes(op)) await refresh();
  return out;
};
async function refresh() { subscription(await invoke("snapshot",null)); }
panel.hass = {
  callWS: msg => rpc(msg.type.split("/").pop(),msg.payload),
  fetchWithAuth: async (url,opt) => {
    const result=await rpc("import",await opt.body.text());
    return {ok:!result.code,json:async()=>result};
  },
  connection: {subscribeMessage: async callback=>{
    subscription=callback;
    callback(await rpc("subscribe"));
    return ()=>{subscription=null;};
  }}
};
"""


def run(browser, width, output):
    page = browser.new_page(viewport={"width": width, "height": 900}, timezone_id="Europe/Oslo")
    page.set_default_timeout(5000)
    page.route("**/*", lambda route: route.fulfill(content_type="text/html",
               body="<meta charset=utf-8><style>body{margin:0}</style>"))
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("dialog", lambda d: d.accept())
    page.goto("https://trial.invalid/")
    page.add_script_tag(path=str(ROOT / "custom_components/bryggedagsassistent/panel.js"))
    with TemporaryDirectory() as temp:
        path = Path(temp) / "browser.sqlite"
        now = NOW
        engine = Service(path, create=True, clock=lambda: now, monotonic=lambda: now)

        def invoke(op, data):
            if op == "snapshot":
                return engine.snapshot("browser")
            if op == "import":
                data = data.encode("utf8")
            return engine.call("browser", "operator", True, op, data)

        def click(title):
            page.get_by_role("button", name=title, exact=True).click()
            page.wait_for_function("!panel.busy")

        def check_size():
            assert page.locator("main").evaluate("m=>m.scrollWidth<=m.clientWidth"), width

        try:
            page.expose_function("invoke", invoke)
            page.add_script_tag(content=HARNESS)
            page.locator("input[type=file]").set_input_files(HERE / "ipl-1.0.json")
            click("Lagre import")
            click("Rediger varighet")
            page.locator("input[type=number]").fill("42")
            click("Start brygging")
            click("Avbryt")
            expect(page.locator("input[type=number]")).to_have_value("42")
            click("Start brygging")
            if width < 500:
                click("Lagre og start")
                assert engine.current.phase["duration_min"] == 42
            else:
                click("Forkast og start med lagret versjon")
                assert engine.current.phase["duration_min"] == 150
            click("Neste fase")
            now += 77000
            page.evaluate("refresh()")
            expect(page.locator(".time")).to_have_text("07:43")
            field = page.locator("textarea")
            field.fill("Innmesk <img src=x> 65,5 °C")
            page.evaluate("refresh()")
            expect(field).to_be_focused()
            expect(field).to_have_value("Innmesk <img src=x> 65,5 °C")
            click("Lagre kommentar")
            assert page.locator("img").count() == 0
            check_size()
            paused = width < 500
            if paused:
                click("Pause")
                expect(page.get_by_role("button", name="Bekreft fasepunkt", exact=False)).to_have_count(0)
            engine.close()
            now += 126000
            engine = Service(path, clock=lambda: now, monotonic=lambda: now)
            page.evaluate("panel.connect()")
            expect(page.locator(".time")).to_have_text("07:43" if paused else "05:37")
            if paused:
                click("Fortsett")
            if output:
                page.screenshot(path=str(output / f"innmesk-{width}.png"))
            page.get_by_role("button", name="Bekreft fasepunkt · Temperatur").click()
            page.wait_for_function("!panel.busy")
            assert engine.current.results[2, 2]["kind"] == "confirmed"
            click("Avslutt")
            expect(page.get_by_text("Sluttrapport bestilt", exact=False)).to_be_visible()
            click("Vis journal")
            expect(page.get_by_text("Gjenopprettet", exact=False)).to_be_visible()
            check_size()
            assert not errors, errors
            print(f"OK {width}px: import, kladd, start, neste, notat, omstart, "
                  f"{'pause 463' if paused else 'aktiv 337'} s, bekreft, slutt, journal.")
        finally:
            engine.close()
            page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--screens", type=Path)
    parser.add_argument("--chromium", help="Path to an installed Chromium, otherwise use Playwright")
    args = parser.parse_args()
    with sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=args.chromium)
        print("Chromium", browser.version)
        for size in (1280, 390):
            run(browser, size, args.screens)
        browser.close()
