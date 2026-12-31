"""Compare operator-visible behavior with the 2026.11.07-1 delivery."""
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import yaml
from zipfile import ZipFile

from fixtures import HERE, IPL, NOW
from bryggedagsassistent.archive import NONE, SAMPLE
from bryggedagsassistent.brew import Brew, COMMANDS
from bryggedagsassistent.contracts import ROOT, encode

SENSORS = dict(status="status", remaining="tid_til_ferdig_bryggedag", estimated="estimert_ferdig_bryggedag",
               comment="siste_fasepunktkommentar", active_phase="aktiv_fase", phase_overview="faseoversikt",
               phasepoints="fasepunktoversikt", next_phasepoint="neste_fasepunkt", timers="timeroversikt",
               issues="driftsmeldinger", command="kommandoresultat")


class Original(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.t = NOW
        self.reload()

    def reload(self):
        self.b = Brew(self.root, "Europe/Oslo", self.t)

    def act(self, key, value=None, expect="Utført", delay=3000):
        self.t += delay
        self.b.run(self.t, key, value)
        self.assertEqual(self.b.result, expect, (key, self.b.message))

    def start(self):
        self.act("template", SAMPLE)
        self.act("start")
        self.act("neste_fase")

    def test_original_dashboard(self):
        raw = (HERE / "reference.yaml").read_bytes()
        # Preserve the original live views byte for byte except the former discard notice.
        operator = raw.decode().split("- title: Templateeditor\n")[0].replace(
            "Start bruker den **lagrede** versjonen av valgt template. Lagre eller forkast ulagrede endringer i Templateeditor før start.",
            "Start bruker alltid den **lagrede** versjonen av valgt template og forkaster ulagrede editorendringer.")
        self.assertEqual(sha256(operator.encode()).hexdigest(), "a064b7ae5fb025e4bc080c4233043e040afb260c739dc63cf247f589c2f86d9a")
        self.assertEqual(sha256(raw.split(b"- title: Teknisk\n")[1]).hexdigest(), "ec71a3fad292e637831ea8801a9cf006db4b5a9fd84ad94b24068a68a5b6d67d")
        self.assertEqual((ROOT / SAMPLE).read_bytes(), IPL)
        views = yaml.safe_load(raw)["views"]
        self.assertEqual([v["title"] for v in views], ["Bryggedag", "Templateeditor", "Teknisk"])
        self.assertEqual([c["title"] for c in views[0]["cards"] if c.get("title") in
                          ["Tidslinje", "Fasepunkter", "Tidsstyring"]], ["Tidslinje", "Fasepunkter", "Tidsstyring"])
        expected = set(re.findall(r"(\w+)\.brygging_(\w+)", raw.decode()))
        self.assertEqual(views[1]["cards"][0]["type"], "custom:brewday-template-editor")
        self.assertEqual(len(expected), 34)
        self.assertEqual(len(self.b.spec), 230)  # Preserve existing HA entity IDs.
        self.assertLessEqual(expected, {(d["platform"], k) for k, d in self.b.spec.items()})
        self.assertEqual(set(COMMANDS), {k for k, d in self.b.spec.items() if d["platform"] == "button"})

    def test_ipl_original_sensors(self):
        # SHA-256 of canonical state + attributes from reference-probes.cjs --snapshots.
        # Exclude only the integration build number from the eleven sensors under comparison.
        samples = json.loads((HERE / "ipl-projections.json").read_bytes())
        self.b.run(samples[0][0], "template", SAMPLE)
        keys = {v: k for k, v in COMMANDS.items()}
        for t, command, digest in samples:
            if command == "PHASE_NOTE":
                self.b.run(t, "fasepunktkommentar", "Måling 76,5")
            v, a, _ = self.b.run(t, None if command == "TICK" else keys[command])
            projection = {key: dict(state=v[name], attributes=a.get(name, {}).copy()) for key, name in SENSORS.items()}
            del projection["status"]["attributes"]["flow_version"]
            self.assertEqual(sha256(encode(projection)).hexdigest(), digest, (t, command, v["aktiv_fase"]))

    def test_all_slots_and_template_save(self):
        self.act("template", SAMPLE)
        self.act("fase_01_varighet_min", 42)
        self.act("fase_01_rekkefolge", 2)
        self.assertEqual(self.b.values["fase_02_rekkefolge"], 1)
        self.act("rediger_fase", self.b.options["rediger_fase"][0])
        self.act("punkt_01_navn", "Nytt navn")
        self.act("punkt_01_tid_ref", "Faseslutt")
        self.act("punkt_01_tid_min", -2)
        self.act("punkt_01_bekreftelse", "Nei")
        self.act("rediger_timer", self.b.options["rediger_timer"][1])
        self.act("timer_navn", "Tid igjen")
        self.act("timer_start_offset_min", 13)
        self.act("timer_pauseoppforsel", "Fortsett etter klokke")
        self.act("lagre_template")
        with ZipFile(next(self.b.archive.backups.iterdir())) as z:
            self.assertEqual(z.read(SAMPLE), IPL)
        self.reload()
        self.act("template", SAMPLE)
        self.assertEqual(self.b.values["punkt_01_navn"], "Nytt navn")
        self.assertEqual(self.b.values["fase_01_varighet_min"], 150)  # derived on save
        self.act("rediger_timer", self.b.options["rediger_timer"][1])
        self.assertEqual(self.b.values["timer_start_offset_min"], 13)
        for idx in range(15):
            for key in ("rediger_fase", "rediger_timer"):
                self.act(key, self.b.options[key][idx])
            for key, d in self.b.spec.items():
                val = self.b.values[key]
                if d["platform"] == "select":
                    self.assertIn(val, self.b.options[key])
                elif d["platform"] == "number":
                    self.assertTrue(d["min_value"] <= val <= d["max_value"])
                elif d["platform"] == "text":
                    self.assertLessEqual(len(val), d["max_length"])

    def test_saved_and_external_changes(self):
        self.act("template", SAMPLE)
        self.act("fase_01_varighet_min", 42)
        self.act("start", expect="Sperret")
        self.act("forkast_templateendringer")
        self.act("start")
        self.assertEqual(self.b.attrs["aktiv_fase"]["planned_duration_min"], 150)
        self.act("fase_01_varighet_min", 24, "Sperret")
        self.act("avslutt")
        self.act("klargjor_ny_bryggedag")
        self.assertEqual(self.b.name, NONE)
        self.act("template", SAMPLE)
        path = self.b.archive.folder(SAMPLE) / SAMPLE
        path.write_bytes(IPL + b" ")
        self.act("lagre_template", expect="Sperret")
        self.act("start", expect="Sperret")
        self.assertEqual(path.read_bytes(), IPL + b" ")
        self.act("forkast_templateendringer")
        self.act("start")

    def test_innmesk_json_restore(self):
        for paused, remaining in ((False, "5:37"), (True, "7:43")):
            self.start()
            self.act("fasepunktkommentar", "76,5", delay=76000)
            self.act("lagre_fasepunktkommentar", delay=1000)
            if paused:
                self.act("pause", delay=0)
            self.assertEqual(self.b.attrs["neste_fasepunkt"]["time_until_due"], "7:43")
            sid = self.b.session["id"]
            self.t += 126000
            self.reload()
            self.assertEqual(self.b.session["id"], sid)
            self.assertEqual(self.b.attrs["neste_fasepunkt"]["time_until_due"], remaining)
            self.assertEqual(self.b.attrs["siste_fasepunktkommentar"]["comment_text"], "76,5")
            restored = [e for e in self.b.session["events"] if e["kind"] == "state_restored"]
            self.assertEqual([(e["phase"],e["attempt"],e["name"]) for e in restored], [("02",1,"Fyll meskevann")])
            self.act("avslutt")
            self.act("klargjor_ny_bryggedag")

    def test_bounce_and_restart_phase(self):
        self.start()
        self.act("bekreft_fasepunkt")
        self.act("bekreft_fasepunkt", delay=1999, expect="Ignorert dobbelttrykk")
        self.assertEqual(len(self.b.view(self.t).done), 1)
        self.assertEqual(self.b.session["events"][-1]["result"], "Ignorert dobbelttrykk")
        self.act("bekreft_fasepunkt", delay=1)
        self.assertEqual(len(self.b.view(self.t).done), 2)
        self.act("tilbake")
        self.act("neste_fase")
        self.assertEqual(self.b.view(self.t).done, {})
        self.assertEqual(self.b.attrs["neste_fasepunkt"]["time_until_due"], "9:00")
        self.act("fasepunkt_for_kommentar", self.b.options["fasepunkt_for_kommentar"][3])
        self.act("fasepunktkommentar", "<script>alert(1)</script>")
        self.act("lagre_fasepunktkommentar")
        self.act("generer_rapport")
        self.act("avslutt")
        self.act("klargjor_ny_bryggedag")
        self.act("generer_historisk_rapport")
        self.assertEqual(self.b.attrs["rapportarkiv"]["total_count"], 3)
        for p in self.b.archive.report_files():
            html = p.read_text()
            self.assertNotIn("<script>", html)
            for s in ("&lt;script&gt;", "Innmesk (forsøk 2)", "Knappetrykk fra dashboard", "Tidsmålinger"):
                self.assertIn(s, html)

    def test_journal_failure_and_corruption(self):
        self.start()
        raw = self.b.archive.current.read_bytes()
        with patch.object(self.b.archive, "persist", side_effect=OSError("Full disk")):
            self.act("neste_fase", expect="Feilet")
        self.assertEqual(self.b.values["aktiv_fase"], "Innmesk")
        self.assertEqual(self.b.archive.current.read_bytes(), raw)
        journal = self.b.archive.path(self.b.session["id"])
        broken = journal.read_bytes().replace(b'"seq":1', b'"seq":8')
        journal.write_bytes(broken)
        self.reload()
        self.assertEqual(self.b.values["status"], "error")
        self.act("start", expect="Sperret")
        self.assertEqual(journal.read_bytes(), broken)
        self.act("nodavslutt_ved_systemfeil")
        self.assertEqual(self.b.values["status"], "idle")
        self.assertEqual(journal.read_bytes(), broken)
        self.assertEqual(self.b.attrs["sesjonsarkiv"]["unfinished_count"], 1)

    def test_storage_and_finish(self):
        self.act("oppdater_templateliste")
        self.act("oppdater_systemkontroll")
        self.start()
        for _ in range(11):
            self.act("neste_fase")
        self.assertEqual(self.b.values["status"], "completed")
        self.act("klargjor_ny_bryggedag")
        folder = self.b.archive.reports_for(self.b.history)
        for i in range(101):
            (folder / f"{i}-brewday-report.html").write_text("test")
        unrelated = folder / "annet.html"
        unrelated.write_text("keep")
        self.act("behold_siste_100_rapporter")
        self.assertEqual(self.b.attrs["rapportarkiv"]["total_count"], 100)
        self.assertEqual(unrelated.read_text(), "keep")
