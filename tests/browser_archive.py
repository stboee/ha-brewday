"""Exercise the shipped Lovelace card and file operations with an in-process transport."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
from zipfile import ZipFile
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

from fixtures import NOW
from bryggedagsassistent.contracts import ROOT, VERSION
from bryggedagsassistent.brew import Brew
from bryggedagsassistent.workspace import Transfers

HOST = "http://127.0.0.1:19198"
ASSETS = f"/brewday-assets/{VERSION}/"


def run(folder, pw):
    brew = Brew(folder,"Europe/Oslo",NOW)
    transfers = Transfers()
    now = NOW
    errors = []
    draft = False
    def rpc(data):
        nonlocal now,draft
        if data["op"] == "draft":
            draft = data["payload"]["dirty"]
            return {}
        now += 3000 if data["op"] != "state" else 0
        return transfers.run(brew,now,data["op"],data["payload"],draft)

    def serve(route):
        path = urlsplit(route.request.url).path
        if path == "/":
            route.fulfill(content_type="text/html",body=f"""<body style='margin:0'><script type=module>
            import '{ASSETS}editor-card.js';
            const card=document.createElement('brewday-template-editor');
            card.setConfig({{screen:location.hash.slice(1),status:'s',selection:'t'}});
            document.body.append(card);
            card.hass={{user:{{id:'browser',is_admin:true}},connection:{{}},themes:{{darkMode:location.search==='?dark'}},
             callWS:window.rpc,states:{{s:{{state:'idle'}},t:{{state:'Ingen valgt'}}}}}};
            </script>""")
        elif path.startswith(ASSETS):
            route.fulfill(path=ROOT / Path(path).name)
        else:
            route.abort()

    browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM"),args=["--no-sandbox"])
    page=browser.new_page(viewport={"width":1440,"height":1100},locale="nb-NO")
    page.set_default_timeout(11000)
    page.on("pageerror",lambda e: (errors.append(e.message),print(e.stack[:350])))
    page.on("console",lambda m: errors.append(m.text[:180]) if m.type=="error" else None)
    page.expose_function("rpc",rpc)
    page.route("**/*",serve)
    def go(screen):
        page.goto("about:blank")
        page.goto(HOST+"/#"+screen)
        return page.frame_locator("iframe").first
    def click(k):
        f.locator(f'[data-a="{k}"]:visible').first.click()
    def ready(q):
        f.locator(q).first.wait_for()

    try:
        f=go("editor")
        ready(".pcard")
        click("time:02_09")
        click("increment:02_09")
        f.get_by_text("9 t 46 min",exact=True).first.wait_for()
        click("undo")
        f.get_by_text("9 t 45 min",exact=True).first.wait_for()
        click("time:02_01")
        click("pAdd")
        click("pStep")
        f.locator('[data-p="0"]').fill("Kontroller nivået")
        page_pdf=browser.new_page()
        page_pdf.set_content("<h1>Kontroller vannmengden</h1>")
        pdf=page_pdf.pdf()
        page_pdf.close()
        video=bytes(page.evaluate("""async()=>{
          const canvas=document.createElement('canvas');
          canvas.width=96;canvas.height=64;
          const ctx=canvas.getContext('2d'),stream=canvas.captureStream(12);
          const capture=new MediaRecorder(stream,{mimeType:"video/webm;codecs=vp8"});
          const chunk=new Promise(resolve=>capture.ondataavailable=e=>resolve(e.data));
          capture.start();
          for(const color of ["#167561","#fff","#ffb300"]){
            ctx.fillStyle=color;ctx.fillRect(0,0,96,64);
            await new Promise(r=>setTimeout(r,150));
          }
          capture.stop();
          return Array.from(new Uint8Array(await (await chunk).arrayBuffer()));
        }"""))
        f.locator("#pInput").set_input_files([
            dict(name="icon.png",mimeType="image/png",buffer=(ROOT/"brand/icon.png").read_bytes()),
            dict(name="test.pdf",mimeType="application/pdf",buffer=pdf),
            dict(name="test.webm",mimeType="video/webm",buffer=video)])
        ready('[data-a="pFile:2"]')
        click("saveAs")
        f.locator("#libname").fill("Prøve")
        click("ok")
        f.get_by_text("Lagret i Home Assistant",exact=False).first.wait_for()
        assert "Prove.json" in brew.archive.options
        click("export")
        with page.expect_download() as downloaded:
            click("zip")
        z=downloaded.value.path()
        with ZipFile(z) as archive:
            assert set(archive.namelist())=={"Prove.json","icon.png","test.pdf","test.webm"}
        print("Procedure, upload, save as and complete ZIP OK")
        f=go("brew")
        ready("#selection")
        f.locator("#selection").select_option(label="Prove.json")
        ready('[data-a="start"]:enabled')
        click("start")
        ready("#upcoming")
        click("next")
        ready('[data-a="docs:02_01"]')
        click("allphases")
        ready("#ppTimes table")
        page.keyboard.press("Escape")
        click("prevAsk")
        click("prev")
        ready('[data-a="next"]')
        f.locator("#timeline").get_by_text("Oppvarming av bryggevann").first.wait_for()
        now += 149*60000
        brew.run(now)
        ready('[data-state="waiting_event"]')
        click("next")
        ready('[data-a="docs:02_01"]')
        click("docs:02_01")
        ready("#modal li")
        click("file:0")
        ready("dialog img")
        page.keyboard.press("Escape")
        click("file:1")
        page.get_by_role("link",name="Last ned test.pdf").wait_for()
        page.get_by_role("button",name="Lukk PDF").click()
        click("file:2")
        ready("dialog video")
        f.locator("dialog video").evaluate("v=>v.readyState>=1||new Promise((ok,fail)=>{v.onloadedmetadata=()=>ok(true);v.onerror=fail;setTimeout(()=>fail(Error('video')),4000)})")
        assert f.locator("dialog video").evaluate("v=>v.videoWidth")==96
        f.locator("dialog video").evaluate("async v=>{v.muted=true;await v.play()}")
        page.keyboard.press("Escape")
        page.keyboard.press("Escape")
        ready("#note")
        now = brew.view(now).attempts[-1]["start"] + 209000  # save advances another three seconds
        f.locator("#note").fill("Prøvenotat · 76,5 °C før innmesk")
        click("note")
        f.locator("#lastNote").get_by_text("Prøvenotat",exact=False).first.wait_for()
        assert f.locator("#timeline .spent").count()==3
        assert f.locator("#timeline .mins").first.locator("i").count()==15
        assert "5:28" in f.locator("#upcoming").inner_text()
        assert f.locator("#upcoming .blue.round").count()==1
        if os.getenv("BREWDAY_SCREENSHOT"):
            page.set_viewport_size({"width":1440,"height":1490})
            page.mouse.move(0,0)
            f.locator("#toast").wait_for(state="hidden",timeout=9000)
            page.locator("iframe").first.screenshot(path=os.environ["BREWDAY_SCREENSHOT"], animations="disabled")
        click("pause")
        ready('[data-state="paused"]')
        click("observe")
        f.locator("#upload").set_input_files(ROOT/"brand/icon.png")
        click("addObs")
        f.get_by_text("Vis vedlegg · 1").first.wait_for()
        for w in [320,390,768,950,951,1024,1280,1440,1920]:
            page.set_viewport_size({"width":w,"height":1000})
            page.wait_for_timeout(60)
            assert f.locator("html").evaluate("el=>el.scrollWidth<=el.clientWidth+1"),w
            assert f.locator(".workHead .slotBlank:visible").count()==(3 if w>=951 else 0)
            assert f.locator(".reportRow .slotBlank:visible").count()==1
            if w>=951:
                l,r=[f.locator(v).bounding_box() for v in ("#timeSide","#pointsSide")]
                assert l["x"]<r["x"] and abs(r["width"]/l["width"]-2)<.04
        print("Brew, note, procedure, live upload, pause and responsive layout OK")
        click("pause")
        ready('[data-state="running"]')
        now += 400000
        brew.run(now)
        ready("#upcoming .red.sq")
        assert f.locator("#pointList .green.round").count()==1
        click("confirm")
        ready("#pointList .checked")
        click("generate")
        ready(".reportLink")
        f.locator(".reportLink").first.click()
        ready("dialog iframe")
        page.keyboard.press("Escape")
        click("stopBrew")
        click("finish")
        click("prepare")
        click("reset")
        ready("#selection")
        click("historical")
        ready(".reportLink")
        f=go("system")
        ready(".checkline")
        click("expandall")
        ready(".explanation")
        print("Reports and expandable system checks OK")
        f=go("editor")
        ready(".pcard")
        f.locator("#file").set_input_files(dict(name="Prove.zip", mimeType="application/zip",buffer=z.read_bytes()))
        f.get_by_role("heading",name="Prove-2",exact=True).first.wait_for()
        click("pChoose")
        click("pLink:3")
        ready('[data-a="pFile:3"]')
        click("saveAs")
        f.locator("#libname").fill("Kopi")
        click("ok")
        f.get_by_text("Lagret i Home Assistant",exact=False).first.wait_for()
        assert len(brew.archive.read_template("Kopi.json")[0]["files"])==4
        assert not errors,errors
        print("PDF dialog, WebM decoding, ZIP import and session attachment reuse OK")
    except Exception:
        print(f.locator("body").inner_text(timeout=800)[-500:])
        page.screenshot(path="evidence/failed.png")
        raise
    finally:
        browser.close()
        transfers.tmp.cleanup()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        run(Path(tmp),pw)
