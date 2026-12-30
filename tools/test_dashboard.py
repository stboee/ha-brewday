"""User-visible invariants. Keep these separate from the whole-view fingerprint."""
from pathlib import Path
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]
VIEWS = yaml.safe_load((ROOT / "custom_components/bryggedagsassistent/dashboard.yaml").read_bytes())["views"]
CARDS = {c["title"]: c for c in VIEWS[0]["cards"]}


class Operator(unittest.TestCase):
    def test_layout(self):
        """HA-BRY-001, HA-LIV-001..007."""
        self.assertEqual(list(CARDS), ["Start bryggedag", "Skjulte bryggedagskort", "Tidslinje",
                                       "Fasepunkter", "Tidsstyring", "Bryggedagen er avsluttet",
                                       "Bryggedag utilgjengelig"])
        for k in ("Tidslinje", "Fasepunkter", "Tidsstyring"):
            hidden = {r["state_not"] for r in CARDS[k]["visibility"]}
            self.assertEqual(hidden, {"idle", "completed", "ended", "error", "unknown", "unavailable"})

    def test_minute_grid(self):
        """HA-TL-001..007. A percent bar cannot replace the minute cells."""
        buttons, content = CARDS["Tidslinje"]["cards"]
        self.assertEqual([b["name"] for b in buttons["cards"]], ["Neste fase", "Tilbake"])
        self.assertIn("confirmation", buttons["cards"][1]["tap_action"])
        for fragment in ("row_len = 15", "total_chars = total + overtime", "i < blue %}🟦",
                         "i < total %}⬜", "else %}🟩", "Tid brukt", "Tid igjen", "Overtid",
                         "progress_percent", "🟢", "🔵", "⚪"):
            self.assertIn(fragment, content["content"])

    def test_heading_and_points(self):
        """HA-PKT-001..005. Header and list have different status precedence."""
        grid, points = CARDS["Fasepunkter"]["cards"][:2]
        self.assertEqual(grid["cards"][0]["name"], "Bekreft fasepunkt")
        header = grid["cards"][1]["content"]
        for term in ("'🟥' if overdue and confirm", "'🔴' if overdue", "'🟦' if confirm else '🔵'",
                     "time_until_due", "phasepoint_name", "Bekreftelsespunkt oversittet", "Neste fasepunkt"):
            self.assertIn(term, header)
        for term in ("'Bekreftet' %}{% set symbol = '✅'", "'Passert' %}{% set symbol = '🟢'",
                     "next_id and p.requires_confirmation %}{% set symbol = '🟦'",
                     "next_id %}{% set symbol = '🔵'", "requires_confirmation %}{% set symbol = '⬜'",
                     "else %}{% set symbol = '⚪'", "p.description", "p.expected_value", "p.timing",
                     "p.type", "p.time_until_due", "p.name"):
            self.assertIn(term, points["content"])

    def test_notes_and_clock(self):
        """HA-PKT-006..008, HA-TID-001..006."""
        form, receipt, save = CARDS["Fasepunkter"]["cards"][2:]
        self.assertEqual([f["name"] for f in form["entities"]], ["Fasepunkt", "Kommentar"])
        self.assertEqual(receipt["title"], "Sist lagret fasepunktkommentar")
        self.assertEqual(save["cards"][0]["name"], "Lagre fasepunktkommentar")
        pause, resume, eta, timers, last, report, buttons = CARDS["Tidsstyring"]["cards"]
        self.assertEqual([c["card"]["cards"][0]["name"] for c in (pause, resume)], ["Pause", "Fortsett"])
        self.assertEqual([f["name"] for f in eta["entities"]], ["Tid til ferdig bryggedag", "Estimert ferdig"])
        self.assertEqual([c["title"] for c in (timers, last, report)], ["Aktive timere", "Siste kommando", "Siste rapport"])
        self.assertEqual([b["name"] for b in buttons["cards"]], ["Generer rapport", "Avslutt"])
        self.assertIn("confirmation", buttons["cards"][1]["tap_action"])
