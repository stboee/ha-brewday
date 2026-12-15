"""AP4b: negative controls for documentation, interfaces and SQLite. No live HA."""
import copy
import sqlite3
import unittest
from contextlib import closing

from jsonschema import ValidationError

from controls import compare_schema, inventory, read_controls, snapshot, validate_report, validate_restore
from design import ROOT, SPEC, check_plan, read_sources
from storage_docs import catalog


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.req, _, cls.schema = read_sources()
        cls.cfg = read_controls(SPEC)
        cls.ddl = (SPEC / "storage.sql").read_text(encoding="utf8")
        cls.db = sqlite3.connect(":memory:")
        cls.addClassCleanup(cls.db.close)
        cls.db.executescript(cls.ddl)
        cls.expected = snapshot(cls.db)
        cls.cols = catalog(cls.db, cls.ddl, {r["id"] for r in cls.req["krav"]})

    def test_handover(self):
        source = (ROOT / "OVERLEVERING.md").read_text(encoding="utf8")
        check_plan(self.req, source)
        for bad in (source.replace("| 7 |", "| 6 |"), source.replace("106 krav", "102 krav"),
                    source.replace("AP4b-1", "AP3.1-1")):
            with self.assertRaisesRegex(ValueError, "Overlevering"):
                check_plan(self.req, bad)

    def test_degraded_policy(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["checks"][3][3] = "warn"
        with self.assertRaisesRegex(ValueError, "Startvern: SC-04"):
            inventory(self.db, self.cols, cfg, self.req, self.schema)

    def test_coverage(self):
        links, blank = inventory(self.db, self.cols, self.cfg, self.req, self.schema)
        self.assertEqual(len(links), 162)
        self.assertEqual(sum(k.startswith("db.") for k in blank), 27)
        self.assertEqual(sum(k.startswith("msg.") for k in blank), 90)
        self.assertEqual(sum(target.startswith("@") for target, _ in links.values()), 22)

    def test_absence(self):
        for change in ("extra", "missing", "duplicate"):
            cfg = copy.deepcopy(self.cfg)
            if change == "extra":
                cfg["absence"][0][2] += " db.events.at_ms"
            elif change == "missing":
                cfg["absence"].pop()
            else:
                cfg["absence"].append(cfg["absence"][0])
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "[Ff]ravær"):
                inventory(self.db, self.cols, cfg, self.req, self.schema)

    def test_field_bindings(self):
        for index, value in [(0, "templates2"), (1, "Templaterev"), (2, "template_id:revision"),
                             (3, ""), (3, "Oppdiktet")]:
            cfg = copy.deepcopy(self.cfg)
            cfg["bindings"][0][index] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                inventory(self.db, self.cols, cfg, self.req, self.schema)

    def test_optional_parent(self):
        cfg = copy.deepcopy(self.cfg)
        row = next(r for r in cfg["bindings"] if r[1] == "Sluttvisning.error/Feil")
        row[1] = "Feil"
        with self.assertRaisesRegex(ValueError, "Mister null"):
            inventory(self.db, self.cols, cfg, self.req, self.schema)

    def test_missing_recipient(self):
        model = copy.deepcopy(self.schema)
        model["$defs"]["Gjenoppretting"]["x-consumers"].remove("Rapport")
        with self.assertRaisesRegex(ValueError, "Mangler mottaker: .*delta_ms"):
            inventory(self.db, self.cols, self.cfg, self.req, model)

    def test_missing_derived_input(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["derived"][0][1] += " events.delta_ms"
        with self.assertRaisesRegex(ValueError, "Gjenoppretting.delta_ms"):
            inventory(self.db, self.cols, cfg, self.req, self.schema)

    def test_check_source(self):
        for index, bad in [(0, "SC-02"), (1, "Ikke registrert"), (2, "never"),
                           (3, "ignore"), (4, "J77"), (6, "")]:
            cfg = copy.deepcopy(self.cfg)
            cfg["checks"][0][index] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                inventory(self.db, self.cols, cfg, self.req, self.schema)

    def test_definition_change(self):
        for before, after, key in [
            ("UPDATE ON events\nBEGIN", "UPDATE ON events WHEN 0\nBEGIN", "trigger:immutable_event"),
            ("CHECK (seq>0)", "CHECK (seq>=0)", "table:events"),
            ("WHERE type='final';", "WHERE type='interim';", "index:one_final"),
            ("user_version = 3", "user_version = 4", "user_version"),
            ("COMMIT;", "CREATE VIEW extra AS SELECT 1; COMMIT;", "view:extra")
        ]:
            with self.subTest(key=key), closing(sqlite3.connect(":memory:")) as changed:
                changed.executescript(self.ddl.replace(before, after, 1))
                self.assertEqual(compare_schema(self.expected, changed), [key])

    def test_read_only(self):
        self.db.execute("PRAGMA query_only=ON")
        before = self.db.total_changes
        self.assertEqual(compare_schema(self.expected, self.db), [])
        self.assertEqual(self.db.total_changes, before)

    def report(self, scope="start"):
        rows = [dict(check_id=key, source=src, method=method, target=target, observed="Testmåling",
                     level="ok", status="ok", blocks_start=False, conclusion="Godkjent", remedy=None)
                for key, src, group, _, _, method, target, _ in self.cfg["checks"]
                if group == "both" or scope == "start"]
        return dict(scope=scope, checked_ms=1000, allowed=scope == "start", checks=rows,
                    integration_version="test", panel_version="test", data_version=3,
                    last_command=None, restore_result="none", gate=dict(owner="start" if scope == "start" else "free", activity="idle"))

    def verify(self, report, scope="start"):
        validate_report(report, self.cfg, self.schema, 3, scope)

    def test_scopes(self):
        inspect = self.report("inspect")
        self.verify(inspect, "inspect")
        self.verify(self.report())
        self.assertEqual((len(inspect["checks"]), len(self.report()["checks"])), (8, 13))
        with self.assertRaises(ValueError):
            self.verify(inspect)
        with self.assertRaises(ValidationError):
            self.verify(dict(inspect, allowed=True), "inspect")

    def test_stale_or_incomplete(self):
        report = self.report()
        rows = report["checks"]
        for bad in (rows[1:], rows + [dict(rows[0], observed="annen")],
                    rows + [dict(rows[0], check_id="SC-99")], rows[1:] + [dict(rows[0], target="gammelt")]):
            with self.assertRaises(ValueError):
                self.verify(dict(report, checks=bad))

    def test_false_green(self):
        for change in (dict(panel_version=None), dict(data_version=2), dict(data_version=None),
                       dict(gate=dict(owner="free", activity="active"))):
            with self.assertRaises((ValueError, ValidationError)):
                self.verify(dict(self.report(), **change))

    def test_blocked_when_unobserved(self):
        r = self.report()
        r["checks"][3].update(observed=None, status="not_checked", level="error", blocks_start=True,
                               conclusion="Journalen kan ikke leses", remedy="Kontroller lageret")
        with self.assertRaises(ValidationError):
            self.verify(r)
        self.verify(dict(r, allowed=False))
        r["checks"][3]["blocks_start"] = False
        with self.assertRaises(ValueError):
            self.verify(r)

    def test_report_warning(self):
        r = self.report()
        row = next(row for row in r["checks"] if row["check_id"] == "SC-06")
        row.update(status="deviation", level="warning", observed="Ulik sum",
                   conclusion="Kan ikke bekrefte rapport", remedy="Undersøk kopi")
        self.verify(r)
        row.update(observed=None)
        with self.assertRaises(ValidationError):
            self.verify(r)

    def test_unavailable(self):
        r = self.report("inspect")
        r.update(allowed=False, data_version=None, gate=dict(activity="uncertain", owner="free"))
        for row in r["checks"]:
            if row["check_id"] == "SC-08":
                continue
            blocked = row["check_id"] != "SC-06"
            row.update(status="not_checked", blocks_start=blocked, level="error" if blocked else "warning",
                       observed=None, conclusion="Lager ikke tilkoblet", remedy="Undersøk lager")
        self.verify(r, "inspect")

    def test_restore_delta(self):
        for delta in (-337000, 0, None):
            with self.subTest(delta=delta):
                now = 1800000263000
                restored = dict(boot_id="b1", source="journal", status="running",
                                elapsed_ms=263000, phase_duration_ms=600000,
                                relation="none" if delta is None else "next", delta_ms=delta)
                data = dict(template_id=None, template_revision=None, note=None, photos=[],
                            restored=restored, outcome=None, command=None, reason=None, delayed=None,
                            timezone=None, version="test")
                event = dict(schema_version="2.1", session_id="s1", seq=7, revision=5,
                             kind="state_restored", at_ms=now, source="system", request_id=None,
                             phase_id=2, attempt=1, point_id=None if delta is None else 1,
                             due_ms=None if delta is None else now - delta, payload=data)
                validate_restore(event, self.schema)
                with self.assertRaises(ValidationError):
                    validate_restore(dict(event, point_id=1 if delta is None else None), self.schema)
                restored["delta_ms"] = 0 if delta != 0 else -1
                with self.assertRaises((ValidationError, ValueError)):
                    validate_restore(event, self.schema)


if __name__ == "__main__":
    unittest.main()
