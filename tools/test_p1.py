"""AP4b examples: protocol design and in-memory data. Not an implementation."""
import copy
import sqlite3
import unittest
from contextlib import closing

import yaml
from jsonschema import Draft202012Validator, ValidationError

import test_controls
from controls import check_config, read_controls, validate_report
from design import SPEC, read_sources
from p1 import verify, example_allowed


class FirstTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.req, _, cls.schema = read_sources()
        cls.cfg = yaml.safe_load((SPEC / "p1.yaml").read_text(encoding="utf8"))
        cls.checks = read_controls(SPEC)
        cls.client = {"api": 1, "panel_version": "test"}

    def valid(self, key, data):
        return Draft202012Validator({"$defs": self.schema["$defs"], "$ref": "#/$defs/" + key}).is_valid(data)

    def call(self, op, value, **options):
        context = dict(admin=True, client=self.client, server="test")
        context.update(options)
        return example_allowed(self.cfg, self.schema, op, value, **context)

    def report(self, scope="start"):
        fixture = test_controls.Checks()
        fixture.cfg = self.checks
        return fixture.report(scope)

    def test_scope(self):
        ids = verify(self.cfg, self.req, self.schema)
        self.assertEqual(len(ids), 67)
        self.assertTrue({"S05", "S08", "S10", "U07", "J07", "K03", "T02"} <= ids)
        self.assertFalse({"S06", "S09", "R01"} & ids)
        for extra in (" S05", " S06"):
            cfg = copy.deepcopy(self.cfg)
            cfg["slices"][0][1] += extra
            with self.assertRaises(ValueError):
                verify(cfg, self.req, self.schema)

    def test_routes(self):
        for key, value in (("role", "guest"), ("api", 2), ("max_json_bytes", 500),
                           ("actions", ["back"]), ("routes", self.cfg["routes"][1:])):
            with self.assertRaises(ValueError):
                verify(dict(self.cfg, **{key: value}), self.req, self.schema)
        for pos, value in ((1, "Feil"), (2, "Klient"), (3, "write"), (4, "R01")):
            cfg = copy.deepcopy(self.cfg)
            cfg["routes"][0][pos] = value
            with self.assertRaises(ValueError):
                verify(cfg, self.req, self.schema)

    def test_auth_first(self):
        self.assertTrue(self.call("hello", self.client, client=None))
        for op, *_ in self.cfg["routes"]:
            self.assertFalse(self.call(op, self.client, admin=False))
        self.assertTrue(self.call("plans", None))
        self.assertFalse(self.call("plans", {}))
        for client in (None, dict(self.client, api=True), dict(self.client, api=2),
                       dict(self.client, panel_version="old")):
            self.assertFalse(self.call("inspect", None, client=client))
        self.assertFalse(self.call("maintenance", None))

    def test_draft_not_a_save(self):
        mark = dict(template_id="t", base_revision=2, dirty=True)
        self.assertTrue(self.call("draft", mark))
        for extra in (dict(dirty=1), dict(base_revision=0), dict(actor="a"), dict(candidate={})):
            self.assertFalse(self.call("draft", dict(mark, **extra)))
        self.assertFalse(self.call("publish", mark))

    def test_save_scope(self):
        phase = dict(id=1, order_id=1, title="Innmesk", enabled=True, duration_min=10, items=[], attachments=[])
        plan = dict(schema_version="2.1", note="", phases=[phase], timers=[], attachments=[])
        payload = dict(operation="import", name="IPL", template_id=None, base_revision=None,
                       candidate=plan, request_id="a")
        self.assertTrue(self.call("publish", payload))
        self.assertFalse(self.call("publish", dict(payload, operation="create")))
        phase["attachments"] = [dict(media_id="x", revision=1, position=1, title="Bilde")]
        self.assertTrue(self.valid("Bibliotek", payload))
        self.assertFalse(self.call("publish", payload))

    @staticmethod
    def command(**options):
        msg = dict(session_id="s", request_id="a", revision=1, phase_id=1, attempt=1,
                   point_id=2, action="confirm", confirmed=False, note=None, photos=[])
        return dict(msg, **options)

    def test_command_vs_full_contract(self):
        self.assertTrue(self.call("command", self.command()))
        for action in ("back", "emergency_end"):
            data = self.command(action=action, confirmed=True, point_id=None)
            self.assertTrue(self.valid("Kommando", data))
            self.assertFalse(self.call("command", data))
        self.assertFalse(self.call("command", self.command(actor="a")))
        self.assertFalse(self.call("command", self.command(action="pause", confirmed=True, point_id=None)))

    def test_no_partial_phase(self):
        cmd = self.command(action="emergency_end", confirmed=True, point_id=None)
        self.assertTrue(self.valid("Kommando", dict(cmd, phase_id=None, attempt=None)))
        for key in ("phase_id", "attempt"):
            self.assertFalse(self.valid("Kommando", dict(cmd, **{key: None})))

    @staticmethod
    def view(**options):
        data = dict(revision=1, session_id="s1", now_ms=1000, phase_id=1, attempt=1, elapsed_ms=20,
                    phase_end_ms=1600, brew_end_ms=1900, phases=[], points=[], timers=[], last_note=None,
                    allowed=["confirm"], confirm_point_id=1, template_attachments=[], status="running")
        return dict(data, **options)

    def test_paused(self):
        self.assertTrue(self.valid("Visning", self.view()))
        self.assertFalse(self.valid("Visning", self.view(status="paused")))
        for action in ("resume", "end", "report", "note", "next", "back", "pause"):
            view = self.view(status="paused", allowed=[action], confirm_point_id=None)
            self.assertEqual(self.valid("Visning", view), action in ("resume", "end", "report", "note"))

    def test_terminal(self):
        for status in ("completed", "ended", "unfinished"):
            self.assertFalse(self.valid("Visning", self.view(status=status)))
            final = self.view(status=status, allowed=[], phase_id=None, attempt=None, elapsed_ms=None,
                              phase_end_ms=None, confirm_point_id=None)
            self.assertTrue(self.valid("Visning", final))
            self.assertFalse(self.valid("Visning", dict(final, allowed=["next"])))

    def test_no_wrong_target(self):
        for change in (dict(allowed=[]), dict(allowed=["confirm", "confirm"]),
                       dict(allowed=["resume", "confirm"]), dict(attempt=None), dict(confirm_point_id=None)):
            self.assertFalse(self.valid("Visning", self.view(**change)))

    def test_start_lock_and_client(self):
        for change in (dict(panel_version="old"), dict(gate=dict(activity="idle", owner="free"))):
            with self.assertRaises((ValueError, ValidationError)):
                validate_report(dict(self.report(), **change), self.checks, self.schema, 3, "start")

    def test_start_answer(self):
        receipt = dict(request_id="a", result="applied", revision=1, resource_id="s",
                       replayed=False, error=None)
        self.assertTrue(self.valid("Startresultat", dict(control=self.report(), receipt=receipt)))
        for control in (None, self.report("inspect"), dict(self.report(), allowed=False)):
            self.assertFalse(self.valid("Startresultat", dict(control=control, receipt=receipt)))
        self.assertFalse(self.valid("Startresultat", dict(control=self.report(), receipt=dict(receipt, resource_id=None))))
        receipt["replayed"] = True
        self.assertTrue(self.valid("Startresultat", dict(control=None, receipt=receipt)))
        self.assertFalse(self.valid("Startresultat", dict(control=self.report(), receipt=receipt)))

    def test_active_is_not_damage(self):
        status = self.report("inspect")
        status["gate"]["activity"] = "active"
        status["checks"][6].update(status="deviation", level="warning", blocks_start=True,
                                   observed="Aktiv", remedy="Avslutt først.")
        validate_report(status, self.checks, self.schema, 3, "inspect")
        state = dict(control=status, messages=[], active=self.view(), last_close=None, stream_seq=1)
        self.assertTrue(self.valid("Oppdatering", state))
        for change in (dict(active=None), dict(messages=[{}]), dict(stream_seq=0), dict(control=self.report("inspect")),
                       dict(control=self.report())):
            self.assertFalse(self.valid("Oppdatering", dict(state, **change)))
        status["checks"][6]["blocks_start"] = False
        with self.assertRaises(ValueError):
            validate_report(status, self.checks, self.schema, 3, "inspect")

    def test_all_policies_are_pinned(self):
        for i, row in enumerate(self.checks["checks"]):
            for pos, values in ((2, ("both", "start")), (3, ("block", "warn"))):
                cfg = copy.deepcopy(self.checks)
                cfg["checks"][i][pos] = next(s for s in values if s != row[pos])
                with self.assertRaises(ValueError):
                    check_config(cfg, self.req)

    def test_receipt_visibility_after_interruption(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript((SPEC / "storage.sql").read_text(encoding="utf8"))
            sql = ("INSERT INTO command_receipts(request_id,actor_key,request_hash,result,resource_id,revision)"
                   " VALUES('abc','A',?,'applied','s1',1)")
            lookup = ("SELECT resource_id,revision FROM command_receipts "
                      "WHERE request_id='abc' AND actor_key=? AND request_hash=?")
            db.execute(sql, ("a" * 64,))
            db.rollback()
            self.assertIsNone(db.execute(lookup, ("A", "a" * 64)).fetchone())
            db.execute(sql, ("a" * 64,))
            db.commit()
            self.assertEqual(db.execute(lookup, ("A", "a" * 64)).fetchall(), [("s1", 1)])
            for actor, digest in (("B", "a"), ("A", "b")):
                self.assertIsNone(db.execute(lookup, (actor, digest * 64)).fetchone())
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute(sql, ("a" * 64,))


if __name__ == "__main__":
    unittest.main()
