"""Whole-template editing and upgrades use disposable, synthetic archives only."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_runtime import NOW
from bryggedagsassistent import library_root
from bryggedagsassistent.archive import NONE, SAMPLE
from bryggedagsassistent.brew import Brew
from bryggedagsassistent.contracts import DOMAIN, Fault
from bryggedagsassistent.template_library import execute


class Library(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.brew = Brew(self.root / DOMAIN / "lovelace", "Europe/Oslo", NOW)
        self.brew.load(SAMPLE)
        self.original = self.call("open", file=SAMPLE)

    def call(self, op, **data):
        return execute(self.brew, NOW, op, data)

    def test_automatic_ipl_durations(self):
        original = self.original["plan"]
        stored = self.call("save", **self.original)["plan"]
        expected = deepcopy(original)
        for i, minute in [(1, 20), (3, 15), (8, 40), (10, 15)]:
            expected["phases"][i]["duration_min"] = minute
        self.assertEqual(stored, expected)
        self.assertEqual(sum(p["duration_min"] for p in stored["phases"] if p["enabled"]), 585)
        self.assertEqual(self.brew.editor.plan, stored)
        self.assertEqual(len(list(self.brew.archive.backups.iterdir())), 1)
        self.assertEqual(self.call("sample")["plan"], original)

    def test_template_boundaries(self):
        p = self.original["plan"]["phases"][2]
        p["items"] = p["items"][:3]
        p["duration_min"] = 999
        for i, minute in zip(p["items"], (45, 60, 90)):
            i["time"]["offset_min"] = minute
        p["items"][2]["enabled"] = False
        def saved(n):
            result = self.call("create", file=f"test{n}.json", plan=self.original["plan"])
            self.assertEqual(result["plan"]["phases"][2]["duration_min"], n)
        saved(60)
        p["items"][1]["enabled"] = False
        saved(45)
        p["items"][1].update(enabled=True, time=dict(reference="phase_end", offset_min=-75))
        saved(75)
        p["items"] = []
        saved(0)

    def test_template_conflict_and_delete(self):
        first = self.call("create", file="IPA.json", plan=self.original["plan"])
        first["plan"]["note"] = "Ny"
        second = self.call("save", **first)
        self.assertNotEqual(first["rev"], second["rev"])
        for op in ("save", "delete", "create"):
            with self.assertRaises(ValueError):
                self.call(op, **first)
        self.assertEqual(self.call("open", file="IPA.json")["plan"]["note"], "Ny")
        self.assertEqual(self.brew.name, SAMPLE)
        self.brew.load("IPA.json")
        self.call("delete", **second)
        self.assertEqual(self.brew.name, NONE)
        self.assertNotIn("IPA.json", self.call("list")["names"])
        self.assertEqual(len(list(self.brew.archive.backups.iterdir())), 2)

    def test_template_limits(self):
        for filename in ("../A.json", "/tmp/x.json", "x.html", "A"*157 + ".json"):
            with self.assertRaises(ValueError):
                self.call("create", file=filename, plan=self.original["plan"])
        self.original["plan"]["timers"][2]["end"]["ref_id"] = "05_15"
        with self.assertRaises((ValueError, Fault)):
            self.call("save", **self.original)
        self.assertEqual(self.call("open", file=SAMPLE)["rev"], self.original["rev"])

    def test_template_session_isolation(self):
        self.brew.run(NOW, "start")
        self.assertTrue(self.brew.active)
        journal = self.brew.archive.current.read_bytes()
        for op in ("open", "create", "delete", "save", "list", "sample"):
            with self.assertRaises(ValueError):
                self.call(op, **self.original)
        self.assertEqual(self.brew.archive.current.read_bytes(), journal)
        self.assertEqual(library_root(self.root), self.brew.archive.root)
        self.assertEqual(self.brew.session["plan"]["phases"][1]["duration_min"], 15)

    def test_json_folder_upgrade(self):
        old = self.brew.archive.root
        (old / "reports" / "keep.html").write_bytes(b"archive")
        new = library_root(self.root)
        self.assertEqual(new, self.root / "brewday" / "lovelace")
        self.assertFalse(old.exists())
        self.assertEqual(library_root(self.root), new)
        self.assertEqual((new / "reports" / "keep.html").read_bytes(), b"archive")
        other = Brew(new, "Europe/Oslo", NOW)
        self.assertEqual(other.archive.read_template(SAMPLE)[2], self.original["rev"])
        old.mkdir()
        with self.assertRaises(ValueError):
            library_root(self.root)
        self.assertTrue((new / "templates" / SAMPLE).exists())
