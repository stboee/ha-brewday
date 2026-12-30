"""Deliberately break traceability, without modifying the original files."""
from io import StringIO
import json
import unittest

from acceptance import Observed, missing, report
from traceability import blocks, changes, validate


class Traceability(unittest.TestCase):
    def setUp(self):
        self.text = "**B10 · Topp**\n\n| Forfalt | 🟥 |\n\n**B11 · Liste**\n\n| Neste | 🟦 |\n"
        self.rows = [dict(id="B10", navn="Topp", kilder=["HA-PKT-001"], test=["test_demo.Probe.test_run"],
                          rest="Se frist i HA"), dict(id="B11", navn="Liste", kilder=[], rest="Se raden")]
        self.ids = {"HA-PKT-001"}

    def test_symbol_change_and_deletion(self):
        values = validate(self.rows, self.text, self.ids)
        log = [json.dumps(dict(id=k, sha256=v, grunn="Første versjon", dato="2026-12-30", forrige=None))
               for k, v in values.items()]
        self.assertEqual(changes(values, log), {})
        updated = validate(self.rows, self.text.replace("🟥", "🟦"), self.ids)
        self.assertEqual(list(changes(updated, log)), ["B10"])
        with self.assertRaisesRegex(ValueError, "B11"):
            changes({"B10": values["B10"]}, log)
        with self.assertRaisesRegex(ValueError, "B10"):
            changes(values, log + log)

    def test_required_source_and_examples(self):
        with self.assertRaisesRegex(ValueError, "B10"):
            validate(self.rows, self.text, set())
        with self.assertRaisesRegex(ValueError, "B11"):
            validate(self.rows[:1], self.text, self.ids)
        with self.assertRaisesRegex(ValueError, "B09"):
            blocks("| B09 · HA-TL-007 | Minuttruter |  |")
        with self.assertRaisesRegex(ValueError, "B10"):
            blocks(self.text + "\n" + self.text)

    def test_renamed_or_skipped_test_cannot_pass(self):
        class Probe(unittest.TestCase):
            @unittest.skip("Not exercised")
            def test_run(self):
                pass

        suite = unittest.TestSuite([Probe("test_run")])
        self.assertEqual(missing(self.rows, suite), {"test_demo.Probe.test_run": ["B10"]})
        self.rows[0]["test"] = [Probe("test_run").id()]
        self.assertEqual(missing(self.rows, suite), {})
        result = unittest.TextTestRunner(stream=StringIO(), resultclass=Observed).run(suite)
        self.assertTrue(result.wasSuccessful())
        self.assertEqual(report(self.rows, result.passed)[0]["status"], "Mangler bestått prøve")

    def test_model_never_counts_as_product(self):
        row = self.rows[0]
        row["modell"] = row.pop("test")
        self.assertEqual([r["status"] for r in report(self.rows, set(row["modell"]))],
                         ["Kun modell", "Åpen"])
