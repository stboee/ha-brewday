"""Run the production library protocol on isolated directories."""

from base64 import b64decode, b64encode
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import UUID
from zipfile import ZipFile

from fixtures import NOW, ROOT
from bryggedagsassistent.archive import SAMPLE, NONE
from bryggedagsassistent.brew import Brew
from bryggedagsassistent.bundles import sha
from bryggedagsassistent.workspace import Transfers

PHOTO = (ROOT / "custom_components/bryggedagsassistent/brand/icon.png").read_bytes()


class Versions(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.b = Brew(Path(folder.name), "Europe/Oslo", NOW)
        self.a = self.b.archive
        self.t = Transfers()
        self.addCleanup(self.t.tmp.cleanup)
        self.now = NOW
        doc = self.call("sample")["plan"]
        self.name = "2027-03-xx-Gyllen-pils.json"
        doc.update(note="Private test details", schema_version="2.0", files={"photo.png": sha(PHOTO)})
        doc["phases"][1]["items"][0]["procedure"] = dict(
            title="Valve", steps=["Open"], attachments=["photo.png"]
        )
        self.upload("photo.png", PHOTO)
        self.first = self.call("create", file=self.name, plan=doc)
        self.folder = self.a.folder(self.name)

    def call(self, op, **args):
        self.now += 2000
        data = self.t.run(self.b, self.now, op, args)
        self.b.project(self.now)
        return data

    def upload(self, name, data):
        self.call("put", name=name, offset=0, chunk=b64encode(data).decode())

    def get(self, source, name, **args):
        out = bytearray()
        while True:
            reply = self.call("get", source=source, name=name, offset=len(out), **args)
            out.extend(b64decode(reply["chunk"]))
            if len(out) == reply["size"]:
                return bytes(out)

    def test_identity_and_selection(self):
        info = self.first["identity"]
        self.assertEqual(UUID(info["template_id"]).version, 4)
        self.assertIsNone(info["derived_from"])
        self.assertEqual(self.b.name, NONE)
        unchanged = self.call("save", **self.first)
        self.assertEqual(unchanged["rev"], self.first["rev"])
        self.assertFalse(self.call("inventory")["versions"])
        self.b.load(self.name)
        self.first["plan"]["note"] = "Revised"
        new = self.call("save", **self.first)
        renamed = self.call("rename", file=self.name, rev=new["rev"], target="Renamed.json")
        self.assertFalse(self.folder.exists())
        self.assertEqual(self.b.name, "Renamed.json")
        self.assertEqual(renamed["identity"]["template_id"], info["template_id"])
        self.assertEqual(renamed["identity"]["revision"], 3)
        copied = self.call("copy", file="Renamed.json", rev=renamed["rev"], target="Copy.json")
        self.assertEqual(copied["plan"]["revision"], 1)
        self.assertEqual(
            copied["plan"]["derived_from"], dict(name="Renamed", revision=3, template_id=info["template_id"])
        )
        self.assertNotEqual(copied["plan"]["template_id"], info["template_id"])
        self.assertEqual((self.a.folder("Copy.json") / "photo.png").read_bytes(), PHOTO)
        self.call("delete", **renamed)
        self.assertEqual(self.b.name, NONE)
        versions = self.call("inventory")["versions"]
        self.assertEqual([v["revision"] for v in versions], [3, 2, 1])
        self.assertEqual({v["template_id"] for v in versions}, {info["template_id"]})
        restored = self.call(
            "restore", file="Recovered.json", aid=versions[1]["aid"], token=versions[1]["token"]
        )
        self.assertEqual(restored["plan"]["derived_from"]["revision"], 2)
        self.assertEqual(restored["plan"]["note"], "Revised")
        self.assertEqual(self.b.name, NONE)

    def test_deviations(self):
        extra = self.folder / "manual.png"
        extra.write_bytes(PHOTO)
        with self.assertRaises(ValueError):
            self.get("export", self.name, rev=self.first["rev"])
        d = self.call("deviations", file=self.name)
        self.assertEqual(d["problems"], [dict(name=extra.name, kind="extra")])
        args = dict(file=self.name, token=d["token"], choices=[dict(action="link", name=extra.name, index=0)])
        with self.assertRaises(ValueError):
            self.call("resolve", **args)
        extra.write_bytes(PHOTO + b"edit")
        with self.assertRaises(ValueError):
            self.call("resolve", confirmed=True, **args)
        self.assertFalse(list(self.a.backups.iterdir()))
        args["token"] = self.call("deviations", file=self.name)["token"]
        fixed = self.call("resolve", confirmed=True, **args)
        self.assertEqual(fixed["plan"]["files"]["manual.png"], sha(extra.read_bytes()))
        with ZipFile(BytesIO(self.get("export", self.name, rev=fixed["rev"]))) as z:
            self.assertEqual(z.read(extra.name), extra.read_bytes())
        v = self.call("inventory")["versions"][0]
        self.assertEqual(
            self.get("versionFile", "manual.png", aid=v["aid"], token=v["token"]), extra.read_bytes()
        )
        self.call("restore", file="Original.json", aid=v["aid"], token=v["token"])
        self.assertEqual((self.a.folder("Original.json") / extra.name).read_bytes(), extra.read_bytes())
        self.assertNotIn("Original.json", self.a.options)
        r = self.call("deviations", file="Original.json")
        self.call(
            "resolve",
            confirmed=True,
            file=r["file"],
            token=r["token"],
            choices=[dict(action="archive", name=extra.name)],
        )
        self.assertIn("Original.json", self.a.options)
        self.assertFalse((self.a.folder("Original.json") / extra.name).exists())
        self.assertTrue(extra.exists())

    def test_missing_changed(self):
        self.first["plan"]["note"] = "v2"
        self.call("save", **self.first)
        photo = self.folder / "photo.png"
        photo.unlink()
        d = self.call("deviations", file=self.name)
        self.assertEqual(d["problems"][0]["kind"], "missing")
        self.call(
            "resolve",
            file=self.name,
            confirmed=True,
            token=d["token"],
            choices=[dict(name=photo.name, action="recover", **d["recover"][photo.name])],
        )
        self.assertEqual(photo.read_bytes(), PHOTO)
        photo.write_bytes(PHOTO + b"changed")
        d = self.call("deviations", file=self.name)
        self.assertEqual(d["problems"][0]["kind"], "changed")
        self.call(
            "resolve",
            file=self.name,
            confirmed=True,
            token=d["token"],
            choices=[dict(name=photo.name, action="accept")],
        )
        self.assertEqual(self.a.read_template(self.name)[0]["files"][photo.name], sha(photo.read_bytes()))
        photo.write_bytes(b"invalid")
        d = self.call("deviations", file=self.name)
        self.upload("photo.png", PHOTO)
        self.call(
            "resolve",
            file=self.name,
            confirmed=True,
            token=d["token"],
            choices=[dict(name=photo.name, action="upload", digest=sha(PHOTO))],
        )
        self.assertEqual(photo.read_bytes(), PHOTO)

    def test_export_lock_purge(self):
        (self.folder / "manual.png").write_bytes(PHOTO)
        d = self.call("deviations", file=self.name)
        fixed = self.call(
            "resolve",
            file=self.name,
            confirmed=True,
            token=d["token"],
            choices=[dict(action="archive", name="manual.png")],
        )
        fixed["plan"]["note"] = "Changed"
        self.call("save", **fixed)
        versions = self.call("inventory")["versions"]
        with ZipFile(BytesIO(self.get("versions", "all.zip", items=versions))) as z:
            for v in versions:
                self.assertEqual(z.read(v["aid"]), self.get("backup", v["aid"]))
        with self.assertRaises(ValueError):
            self.call("purge", confirmed=True, items=versions)
        with self.assertRaises(ValueError):
            self.call(
                "purge", confirmed=True, risk=True, items=[versions[0], dict(versions[1], token="stale")]
            )
        self.assertEqual(len(list(self.a.backups.iterdir())), 2)
        self.call("purge", confirmed=True, risk=True, items=versions[1:])
        self.b.load(SAMPLE)
        self.b.run(self.now + 1000, "start")
        self.assertTrue(self.b.active)
        self.assertTrue(self.call("inventory")["locked"])
        self.assertTrue(self.get("backup", versions[0]["aid"]))
        for op in ("purge", "resolve", "copy", "rename", "restore", "create", "save", "delete"):
            with self.assertRaisesRegex(ValueError, "låst"):
                self.call(op, confirmed=True, items=versions[:1])
        self.assertTrue((self.a.backups / versions[0]["aid"]).exists())

    def test_attachment_order(self):
        doc = self.first["plan"]
        self.upload("cover.png", PHOTO)
        doc["files"]["cover.png"] = sha(PHOTO)
        proc = doc["phases"][1]["items"][0]["procedure"]
        proc["attachments"].insert(0, "cover.png")
        saved = self.call("save", **self.first)
        self.b.load(self.name)
        self.b.run(self.now + 1000, "start")
        frozen = self.a.replay(self.b.session["id"])["plan"]
        self.assertEqual(
            frozen["phases"][1]["items"][0]["procedure"]["attachments"], ["cover.png", "photo.png"]
        )
        self.assertEqual(frozen["template_id"], saved["plan"]["template_id"])

    def test_technical_export(self):
        (self.folder / "manual.png").write_bytes(PHOTO)
        result = self.get("diagnostics", "info.json")
        self.assertNotIn(b"Private test details", result)
        self.assertNotIn(str(self.a.root).encode(), result)
        self.assertNotIn(PHOTO, result)
        info = json.loads(result)
        self.assertTrue(info["checks"])
        self.assertEqual(
            next(r for r in info["rows"] if r["file"] == self.name)["actual"]["manual.png"], sha(PHOTO)
        )
        (self.folder / self.name).write_bytes(b"broken")
        self.assertTrue(self.call("inventory")["issues"])
        self.assertTrue(json.loads(self.get("diagnostics", "info.json"))["issues"])
