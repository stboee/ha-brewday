"""Exercise the shipped Lovelace templates with isolated Brew projections, without HA."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from jinja2 import Environment, StrictUndefined
import yaml

from fixtures import IPL, NOW, ROOT
from bryggedagsassistent.archive import SAMPLE
from bryggedagsassistent.brew import Brew
from bryggedagsassistent.timeline import Timeline

VIEW = yaml.safe_load((ROOT / "custom_components/bryggedagsassistent/dashboard.yaml").read_bytes())["views"][0]
CARDS = {item["title"]: item["cards"] for item in VIEW["cards"] if "cards" in item}
TIMELINE = CARDS["Tidslinje"][1]
POINTS = CARDS["Fasepunkter"]
NEXT = POINTS[0]["cards"][1]
CLOCK = CARDS["Tidsstyring"]
MINUTE = 60_000


class Screen(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.t = NOW
        self.brew = Brew(self.root, "Europe/Oslo", self.t)
        self.env = Environment(undefined=StrictUndefined)
        self.act("template", SAMPLE)
        self.act("start")
        self.act("neste_fase")
        self.innmesk = self.t

    def act(self, key, value=None, delay=3000):
        self.t += delay
        self.brew.run(self.t, key, value)
        self.assertEqual(self.brew.result, "Utført", self.brew.message)

    def tick(self, seconds):
        self.t = self.innmesk + seconds * 1000
        self.brew.run(self.t)

    def render(self, card, *, fields=None):
        def key(entity):
            self.assertTrue(entity.startswith("sensor.brygging_"))
            return entity.removeprefix("sensor.brygging_")

        attrs = self.brew.attrs | (fields or {})
        rendered = self.env.from_string(card["content"]).render(
            states=lambda entity: self.brew.values[key(entity)],
            state_attr=lambda entity, field: attrs[key(entity)][field],
        )
        return [line.strip() for line in rendered.splitlines() if line.strip()]

    def test_minutes(self):
        """B09. Check rendered rows, including a partly filled last row."""
        for plan, elapsed, expected in [
            (16, 3, ["🟦" * 3 + "⬜" * 12, "⬜"]),
            (16, 18, ["🟦" * 15, "🟦🟩🟩"]),
            (15, 15, ["🟦" * 15]),
            (0, 0, []),
        ]:
            with self.subTest(plan=plan, elapsed=elapsed):
                data = dict(planned_duration_min=plan, elapsed_min=elapsed,
                            remaining_min=max(plan-elapsed, 0), overtime_min=max(elapsed-plan, 0),
                            progress_percent=round(100*elapsed/plan) if plan else 0)
                lines = self.render(TIMELINE, fields={"aktiv_fase": data})
                self.assertEqual([s for s in lines if re.search("[🟦⬜🟩]", s)], expected)
        self.tick(18 * 60)
        lines = self.render(TIMELINE)
        self.assertIn("🟩🟩🟩", lines)
        self.assertIn("**Fremdrift aktiv fase:** 120 %", lines)

    def test_next_and_list(self):
        """B10–11. The first open manual point stays blue in the list when overdue."""
        self.tick(212)
        self.assertEqual(self.render(NEXT), ["# 🔵 5:28", "**Neste fasepunkt**", "Fyll meskevann"])
        self.assertEqual([r[0] for r in self.render(POINTS[1])], ["🔵"] + ["⬜"] * 7)
        self.tick(555)
        self.assertEqual(self.render(NEXT)[:2], ["# 🟦 0:45", "**Neste bekreftelsespunkt**"])
        self.tick(612)
        self.assertEqual(self.render(NEXT), ["# 🟥 -0:12", "**Bekreftelsespunkt oversittet**",
                                             "Temperatur innmesk."])
        rows = self.render(POINTS[1])
        self.assertEqual([r[0] for r in rows], ["🟢", "🟦"] + ["⬜"] * 6)
        self.assertIn("venter -0:12", rows[1])
        self.assertIn("74,5", rows[1])
        self.act("bekreft_fasepunkt")
        self.assertTrue(self.render(POINTS[1])[1].startswith("✅"))

    def test_confirm_target(self):
        """B12. Early confirmation must never consume the earlier automatic point."""
        self.tick(212)
        self.act("bekreft_fasepunkt")
        rows = self.render(POINTS[1])
        self.assertTrue(rows[0].startswith("🔵"))
        self.assertTrue(rows[1].startswith("✅"))
        self.assertEqual(self.render(NEXT)[-1], "Fyll meskevann")
        for _ in range(6):
            self.act("bekreft_fasepunkt")
        self.brew.run(self.t + 3000, "bekreft_fasepunkt")
        self.assertIn("Ingen bekreftelsespunkt er tilgjengelig", " ".join(self.render(CLOCK[4])))
        self.assertEqual(self.brew.values["aktiv_fase"], "Innmesk")

    def test_comment_receipt(self):
        """B13. The selected point and the saved reading must survive a restart."""
        target = next(x for x in self.brew.options["fasepunkt_for_kommentar"] if x.startswith("02_02"))
        self.act("fasepunkt_for_kommentar", target)
        self.act("fasepunktkommentar", "Målt 74,7 °C")
        self.act("lagre_fasepunktkommentar")
        before = self.render(POINTS[3])
        self.assertEqual(before[1:], ["**Fase:** Innmesk", "**Fasepunkt:** Temperatur innmesk.",
                                      "**Kommentar:** Målt 74,7 °C"])
        self.brew = Brew(self.root, "Europe/Oslo", self.t + 126000)
        self.assertEqual(self.render(POINTS[3]), before)

    def test_pause(self):
        """B14. Show the two pause rules side by side with the same anchors."""
        plan = json.loads(IPL)
        timer = plan["timers"][3]
        plan["timers"] = [timer, dict(timer, id="timer_05", order_id=5,
                                      text="Klokke", pause_behavior="continue")]
        events = [dict(kind="started", at=NOW), dict(kind="phase_started", phase="01", at=NOW),
                  dict(kind="paused", at=NOW+2*MINUTE)]
        view = Timeline(plan, events, NOW+2*MINUTE+90000)
        rows = self.render(CLOCK[3], fields={"timeroversikt": {"timers": list(view.timers())}})
        self.assertEqual(rows, ["⏱️ **Bryggedaglengde:** 2:00", "⏱️ **Klokke:** 3:30"])

    def test_deadline_during_restart(self):
        """B21. No update tick while HA is down. One automatic point passes, one waits."""
        self.tick(212)
        self.brew = Brew(self.root, "Europe/Oslo", self.innmesk + 612000)
        self.assertEqual(self.brew.values["status"], "waiting_event")
        self.assertEqual(self.render(NEXT)[0], "# 🟥 -0:12")
        self.assertEqual([r[0] for r in self.render(POINTS[1])[:2]], ["🟢", "🟦"])
        self.assertFalse(any(e["kind"] == "confirmed" for e in self.brew.session["events"]))
