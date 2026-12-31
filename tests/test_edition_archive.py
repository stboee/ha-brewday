"""Product checks on real temporary folders, without a Home Assistant installation."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import yaml
from fixtures import IPL, NOW
from bryggedagsassistent.archive import SAMPLE
from bryggedagsassistent.brew import Brew
from bryggedagsassistent.bundles import sha, unpack
from bryggedagsassistent.contracts import ROOT
from bryggedagsassistent.workspace import Transfers, asset, observation, view_data


class Files(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.clock = NOW
        self.restart()
        self.ws = Transfers()
        self.addCleanup(self.ws.tmp.cleanup)

    def restart(self):
        self.b = Brew(self.root, "Europe/Oslo", self.clock)
        self.a = self.b.archive

    def act(self, key, value=None):
        self.clock += 3000
        self.b.run(self.clock, key, value)
        self.assertEqual(self.b.result, "Utført", self.b.message)

    def start(self, name=SAMPLE):
        self.act("template", name)
        self.act("start")
        self.sid = self.a.pointer()
        self.log = self.a.path(self.sid)
        self.act("neste_fase")

    def test_views(self):
        views = yaml.safe_load((ROOT / "dashboard.yaml").read_bytes())["views"]
        self.assertEqual([(v["title"], v["cards"][0]["screen"]) for v in views],
                         [("Bryggedag","brew"), ("Templateeditor","editor"), ("Teknisk","system")])
        self.assertTrue(all(v["type"] == "panel" and len(v["cards"]) == 1 for v in views))
        self.start()
        v = view_data(self.b, self.clock)
        self.assertEqual((v["phase"],v["next"],v["manual"]),("02","02_01","02_02"))
        self.assertTrue(v["checks"] and v["phases"] and v["attempts"])
        self.act("tilbake")
        with self.assertRaises(ValueError):
            self.ws.run(self.b, self.clock, "act", dict(key=v["key"], action="neste_fase"))

    def test_maintenance(self):
        self.act("template", SAMPLE)
        with self.assertRaises(ValueError):
            self.ws.run(self.b, self.clock, "act", dict(key=view_data(self.b,self.clock)["key"],action="start"), True)
        folder = self.a.folder(SAMPLE)
        previous = ".previous-" + folder.name
        folder.rename(folder.with_name(previous))
        self.restart()
        self.assertIn(previous,self.a.interrupted)
        self.ws.run(self.b,self.clock,"undoSwap",dict(name=previous))
        self.assertEqual((folder/SAMPLE).read_bytes(),IPL)
        with patch("bryggedagsassistent.bundles.space", side_effect=[None, ValueError("full")]):
            with self.assertRaisesRegex(ValueError,"full"):
                self.a.install(SAMPLE,sha(IPL),json.loads(IPL),self.clock)
        self.assertEqual((folder/SAMPLE).read_bytes(),IPL)
        self.assertEqual(list(self.a.backups.iterdir()),[])
        self.a.install(SAMPLE,sha(IPL),json.loads(IPL),self.clock)
        after = (folder/SAMPLE).read_bytes()
        saved = next(self.a.backups.iterdir())
        original_zip = saved.read_bytes()
        with self.assertRaisesRegex(ValueError, "dette sekundet"):
            self.a.install(SAMPLE,sha(after),None,self.clock)
        self.assertEqual(saved.read_bytes(),original_zip)
        self.assertEqual((folder/SAMPLE).read_bytes(),after)

    def test_frozen(self):
        plan = json.loads(IPL)
        data = (ROOT/"brand/icon.png").read_bytes()
        plan.update(schema_version="2.0", files={"foto.png":sha(data)})
        plan["phases"][1]["items"][0]["procedure"] = dict(title="Prøve", steps=["Mål"], attachments=["foto.png"])
        self.a.install("Test.json",None,plan,self.clock,{"foto.png":data})
        self.restart()
        self.start("Test.json")
        self.act("tilbake")
        self.act("neste_fase")
        self.a.install("Test.json",self.b.digest,None,self.clock)
        backup = next(self.a.backups.glob("*.zip"))
        self.assertEqual(unpack(backup.read_bytes(),self.a.contracts),("Test.json",plan,{"foto.png":data}))
        self.restart()
        self.assertIsNone(self.b.error)
        self.assertEqual(asset(self.b,dict(sid=self.sid,source="copy",name="foto.png")),data)
        self.assertEqual(view_data(self.b,self.clock)["phases"][1]["items"][0]["procedure"]["steps"],["Mål"])
        observation(self.b,self.clock,dict(name="bilde.png", scope="point", point="02_01",caption="Måling"),data)
        self.assertEqual(self.a.replay(self.sid)["events"][-1]["attempt"],2)
        self.assertEqual(asset(self.b,dict(sid=self.sid,source="upload",name="bilde.png")),data)
        self.act("avslutt")
        self.assertEqual(self.a.pointer(),self.sid)
        self.act("klargjor_ny_bryggedag")
        self.assertIsNone(self.a.pointer())
        raw = self.log.read_bytes()
        self.act("generer_historisk_rapport")
        self.assertEqual(self.log.read_bytes(),raw)
        path = self.log.parent/"reports"/(self.a.stamp(self.clock)+"-"+self.sid+"-historisk-rapport.html")
        self.assertIn("bilde.png",path.read_text())
        photo = self.log.parent/"uploads"/"bilde.png"
        photo.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
        self.a.inspect()
        self.assertTrue(any("bilde.png" in msg for msg in self.a.orphans))
        self.assertFalse(self.a.problem)  # An observation warning must not damage the log.
        with self.assertRaises(ValueError):
            self.a.report(self.a.replay(self.sid),self.clock,True)

    def test_zip(self):
        for n in ("../x.png", "/x.png", "other/foto.png", "foto.png"):
            data = BytesIO()
            with ZipFile(data,"w") as z:
                z.writestr(SAMPLE,IPL)
                z.writestr(n,b"extra")
            with self.assertRaises(ValueError):
                unpack(data.getvalue(),self.a.contracts)
        plan = json.loads(IPL)
        plan.update(schema_version="2.0", files={"foto.png":"0"*64})
        plan["phases"][0]["procedure"] = dict(title="Test", steps=[], attachments=["foto.png"])
        with self.assertRaises(ValueError):
            self.a.install("Test.json",None,plan,self.clock,{"foto.png":(ROOT/"brand/icon.png").read_bytes()})
        self.assertFalse(self.a.folder("Test.json").exists())

    def test_pointer(self):
        self.start()
        self.assertEqual(json.loads(self.a.current.read_bytes()), {"active_session":self.sid})
        raw, mark = self.log.read_bytes(), self.a.current.stat().st_mtime_ns
        self.b.run(self.clock+1000)
        self.assertEqual(self.log.read_bytes(), raw)
        self.act("pause")
        self.assertTrue(self.log.read_bytes().startswith(raw))
        self.assertEqual(self.a.current.stat().st_mtime_ns, mark)
        self.a.current.unlink()
        self.restart()
        self.assertEqual(self.a.repair["kind"],"pointer")
        proposal = self.a.repair
        with self.assertRaises(ValueError):
            self.ws.run(self.b,self.clock,"repair",dict(proposal=proposal))
        self.ws.run(self.b,self.clock,"repair",dict(proposal=proposal,confirmed=True))
        self.assertEqual(self.b.values["status"],"paused")
        self.a.current.unlink()
        other = self.root/"elsewhere"
        b = Brew(other,"Europe/Oslo",self.clock)
        b.run(self.clock,"template",SAMPLE)
        b.run(self.clock,"start")
        d = b.archive.directory_for(b.archive.pointer())
        d.rename(self.a.sessions/d.name)
        self.restart()
        self.assertIn("Flere",self.b.error)
        self.assertIsNone(self.a.repair)

    def test_damage(self):
        self.start()
        raw = self.log.read_bytes()
        self.log.write_bytes(raw+b'{"seq":')
        self.restart()
        self.assertEqual(self.a.repair["kind"],"tail")
        proposal = self.a.repair
        self.log.write_bytes(raw+b'{"seq":3')
        with self.assertRaises(ValueError):
            self.a.recover(proposal)
        self.a.inspect()
        self.a.recover(self.a.repair)
        self.assertEqual(self.log.read_bytes(), raw)
        self.assertEqual(next(self.log.parent.glob("*.original-*")).read_bytes(),raw+b'{"seq":3')
        corrupt = raw.replace(b'"seq":1',b'"seq":5',1)
        self.log.write_bytes(corrupt)
        self.restart()
        self.assertEqual(self.a.repair["kind"],"emergency")
        self.a.recover(self.a.repair)
        self.assertEqual(self.log.read_bytes(),corrupt)
        self.assertEqual(self.a.records[self.sid],"unfinished")
        self.assertIsNone(self.a.pointer())

    def test_clock(self):
        self.start()
        self.clock += 71000
        self.act("fasepunktkommentar","Test")
        self.act("lagre_fasepunktkommentar")
        self.clock += 126000
        self.restart()
        v = self.b.view(self.clock)
        self.assertEqual(v.due["02_01"]-self.clock,337000)
        self.assertEqual(v.note["text"],"Test")
        self.clock += 700000
        self.restart()
        self.restart()
        hits = [e for e in self.b.session["events"] if e["kind"]=="reached" and e["point"]=="02_01"]
        self.assertEqual(len(hits),1)
        self.assertEqual(self.b.view(self.clock).manual["id"],"02_02")
        self.b.run(self.clock-2000)
        self.assertTrue(self.a.clock_warning)

    def test_paused(self):
        self.start()
        self.clock += 74000
        self.act("pause")
        self.clock += 126000
        self.restart()
        v = self.b.view(self.clock)
        self.assertEqual(v.due["02_01"]-self.clock,463000)
        self.assertTrue(v.paused)
