"""AP2 storage design probes. Synthetic rows exercise SQL, not a running HA installation."""
import hashlib
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from design import SPEC, read_sources
from jsonschema import Draft202012Validator


class Storage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = read_sources()[2]["$defs"]
        cls.ddl = (SPEC / "storage.sql").read_text(encoding="utf8")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "synthetic.sqlite"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript(self.ddl)
        self.sql = self.db.execute

    def test_tables_match_contracts(self):
        for table, contract, extra in [("template_versions", "Templaterevisjon", set()),
                                        ("messages", "Driftsmelding", set()),
                                        ("reports", "Rapport", {"html"}),
                                        ("preferences", "Innstillinger", {"last_backup", "singleton"})]:
            cols = {r[1] for r in self.sql("SELECT * FROM pragma_table_info(?)", (table,))}
            self.assertEqual(cols, set(self.models[contract]["required"]) | extra)
        self.assertEqual(self.sql("PRAGMA foreign_keys").fetchone(), (1,))
        self.assertEqual(self.sql("PRAGMA user_version").fetchone(), (1,))

    def add(self, sid, seq, kind, **fields):
        # Minimal fragments for isolated SQL constraints, not validated input messages.
        row = dict(session_id=sid, seq=seq, kind=kind, **fields)
        self.sql("INSERT INTO events VALUES (?,?,?)", (sid, seq, json.dumps(row)))

    def start(self, sid="s1"):
        self.sql("INSERT INTO sessions VALUES (?, 'running', 1)", (sid,))
        self.add(sid, 1, "started")

    def close_brew(self, sid="s1"):
        self.start(sid)
        self.add(sid, 2, "finished")
        self.sql("UPDATE sessions SET status='completed',revision=2 WHERE session_id=?", (sid,))
        self.sql("INSERT INTO final_jobs VALUES (?,2,'pending',NULL,NULL)", (sid,))

    def report(self, sid="s1", rid="r1"):
        body = b"<p>OK</p>"
        self.sql("INSERT INTO reports VALUES (?,?,2,'ordinary',1,'test.html',?,?)",
                 (rid, sid, hashlib.sha256(body).hexdigest(), body))
        self.sql("UPDATE final_jobs SET state='ready',report_id=? WHERE session_id=?", (rid, sid))

    def test_one_active_including_paused(self):
        self.start()
        states = self.models["Visning"]["properties"]["status"]["enum"]
        for state in states:
            self.sql("UPDATE sessions SET status=?", (state,))
            if state not in {"completed", "ended", "unfinished"}:
                with self.assertRaises(sqlite3.IntegrityError):
                    self.start("s2")
                with self.assertRaises(sqlite3.IntegrityError):
                    self.sql("DELETE FROM sessions")
        self.start("s2")

    def test_rollback_and_reopen(self):
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.start()
            self.add("s1", 3, "paused")
        with closing(sqlite3.connect(self.path)) as other:
            for table in ("sessions", "events"):
                self.assertEqual(other.execute("SELECT count(*) FROM " + table).fetchone(), (0,))

    def test_sequences_and_no_rewrite(self):
        self.close_brew()
        for query in ["DELETE FROM events WHERE seq=1", "UPDATE events SET seq=4",
                      "INSERT INTO events VALUES ('s2',1,'{}')"]:
            with self.assertRaises(sqlite3.IntegrityError):
                self.sql(query)
        with self.assertRaises(sqlite3.IntegrityError):
            self.add("s1", 3, "paused")
        with self.assertRaises(sqlite3.IntegrityError):
            self.add("s2", 1, "started")

    def test_attempt_and_boot_keys(self):
        self.start()
        args = dict(phase_id=1, attempt=1, point_id=3)
        self.add("s1", 2, "confirmed", **args)
        with self.assertRaises(sqlite3.IntegrityError):
            self.add("s1", 3, "skipped", **args)
        self.add("s1", 3, "confirmed", **dict(args, attempt=2))
        boot = dict(restored=dict(boot_id="b1"))
        self.add("s1", 4, "state_restored", payload=boot)
        with self.assertRaises(sqlite3.IntegrityError):
            self.add("s1", 5, "state_restored", payload=boot)
        self.add("s1", 5, "state_restored", payload=dict(restored=dict(boot_id="b2")))

    def test_template_history_and_frozen_copy(self):
        self.sql("INSERT INTO template_versions VALUES ('t1',1,'IPL',0,'{}')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("UPDATE template_versions SET name='X'")
        self.close_brew()
        self.report()
        self.sql("DELETE FROM template_versions")
        self.assertEqual(self.sql("SELECT count(*) FROM events").fetchone(), (2,))
        self.assertEqual(self.sql("SELECT count(*) FROM reports").fetchone(), (1,))

    def test_report_deletion_is_explicit(self):
        with self.db:
            self.close_brew()
            self.report()
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.sql("DELETE FROM reports")
        with self.db:
            self.sql("UPDATE final_jobs SET state='removed',report_id=NULL")
            self.sql("DELETE FROM reports")
        self.assertEqual(self.sql("SELECT state FROM final_jobs").fetchone(), ("removed",))
        self.assertEqual(self.sql("SELECT count(*) FROM events").fetchone(), (2,))

    def test_scoped_cascade(self):
        with self.db:
            for n in ("1", "2"):
                self.close_brew("s"+n)
                self.report("s"+n, "r"+n)
            self.sql("DELETE FROM sessions WHERE session_id='s1'")
        for table in ("sessions", "events", "reports", "final_jobs"):
            self.assertEqual(self.sql("SELECT DISTINCT session_id FROM " + table).fetchall(), [("s2",)])
        self.assertEqual(self.sql("PRAGMA foreign_key_check").fetchall(), [])

    def test_receipt_uniqueness(self):
        reply = dict(request_id="q1", result="ignored", resource_id="s1", revision=1,
                     error=None, replayed=False)
        Draft202012Validator({"$defs": self.models, "$ref": "#/$defs/Svar"}).validate(reply)
        args = ("q1", "opaque", "a"*64, json.dumps(reply))
        self.sql("INSERT INTO receipts VALUES (?,?,?,?)", args)
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("INSERT INTO receipts VALUES (?,?,?,?)", args)

    def test_backup_snapshot(self):
        with self.db:
            self.close_brew()
            self.report()
        with closing(sqlite3.connect(":memory:")) as copy:
            self.db.backup(copy)
            with self.db:
                self.sql("DELETE FROM sessions")
            self.assertEqual(copy.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            self.assertEqual(copy.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(copy.execute("SELECT html FROM reports").fetchone(), (b"<p>OK</p>",))


if __name__ == "__main__":
    unittest.main()
