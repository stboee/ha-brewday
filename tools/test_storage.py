"""AP3.1: isolated tests of the SQL design and illustrative orchestration, not HA code."""
import hashlib
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from threading import Lock
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from jsonschema import Draft202012Validator

from design import SPEC, page, read_sources, table
from storage_docs import catalog, storage_sections

DDL = (SPEC / "storage.sql").read_text(encoding="utf8")
END = ("finished", "aborted", "interrupted")


def checked_idle(db):
    # Only the structural subset of D14d. Full replay must also run in the future application.
    return (db.execute("PRAGMA user_version").fetchone() == (3,)
            and db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            and db.execute("PRAGMA foreign_key_check").fetchall() == []
            and db.execute("SELECT 1 FROM open_sessions").fetchone() is None)


@contextmanager
def reserve(lock, db):
    if not lock.acquire(blocking=False):
        raise ValueError("opptatt")
    try:
        if not checked_idle(db):
            raise ValueError("aktiv eller uavklart")
        yield
    finally:
        lock.release()


def copy_idle(lock, src, dst):
    with reserve(lock, src):
        if not checked_idle(dst):
            raise ValueError("ugyldig mål")
        src.backup(dst)
        if not checked_idle(dst):
            raise ValueError("ugyldig kopi")


def db_open(path):
    db = sqlite3.connect(path, timeout=0.2)
    for setting in ["foreign_keys=ON", "recursive_triggers=ON", "journal_mode=DELETE", "synchronous=EXTRA"]:
        db.execute("PRAGMA " + setting)
    return db


class Storage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.req, _, cls.schema = read_sources()
        cls.models = cls.schema["$defs"]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "synthetic.sqlite"
        self.db = db_open(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript(DDL)
        self.sql = self.db.execute
        self.lock = Lock()
        with self.db:
            self.sql("INSERT INTO templates VALUES ('t',1,0)")
            self.plan(1)

    def plan(self, rev, *, missing_end=False, invalid_target=False, media_rev=None):
        k = "r" + str(rev)
        self.sql("INSERT INTO phases VALUES (?,1,1,1,'Kok',60)", (k,))
        self.sql("INSERT INTO phases VALUES (?,2,2,1,'Kjøling',20)", (k,))
        self.sql("INSERT INTO phase_points VALUES (?,1,4,1,1,'addition','Humle','Tilsett','30 g',"
                 "'phase_end',-10,1)", (k,))
        self.sql("INSERT INTO timers VALUES (?,1,1,1,'Brygg','count_up','follow_pause')", (k,))
        self.sql("INSERT INTO timer_anchors VALUES (?,1,'start','brew_start_actual',NULL,NULL,0)", (k,))
        if not missing_end:
            self.sql("INSERT INTO timer_anchors VALUES (?,1,'end','phasepoint_confirmed',1,?,0)",
                     (k, 9 if invalid_target else 4))
        if media_rev is not None:
            self.bindings(rev, media_rev)
        self.sql("INSERT INTO template_revisions VALUES (?,'t',?,0,'IPL','Øl','2.1')", (k, rev))

    def event(self, kind, sid="s", **data):
        seq = self.sql("SELECT coalesce(max(seq),0)+1 FROM events WHERE session_id=?", (sid,)).fetchone()[0]
        row = dict(session_id=sid, seq=seq, revision=seq, kind=kind, at_ms=seq*1000, source="system",
                   request_id=None, phase_id=None, attempt=None, point_id=None, due_ms=None,
                   reason=None, delayed=None)
        row.update(data)
        self.sql("INSERT INTO events VALUES (:session_id,:seq,:revision,:kind,:at_ms,:source,"
                 ":request_id,:phase_id,:attempt,:point_id,:due_ms,:reason,:delayed)", row)
        return seq

    def start(self, sid="s", k="r1"):
        self.sql("INSERT INTO sessions VALUES (?,?,?,?)", (sid, k, "Europe/Oslo", "test"))
        self.event("started", sid)
        self.event("phase_opened", sid, phase_id=1, attempt=1)

    def finish(self, sid="s", kind="aborted", attempt=1):
        self.event("phase_closed", sid, phase_id=1, attempt=attempt, reason="end")
        seq = self.event(kind, sid, reason="feil" if kind == "interrupted" else None)
        self.job(sid, seq)
        return seq

    def job(self, sid, seq):
        self.sql("INSERT INTO final_jobs VALUES (?,?,'pending',NULL,NULL)", (sid, seq))

    def report(self, rid, seq, sid="s", kind="final"):
        html = ("<!doctype html><meta charset=utf-8><p>Øl " + rid + "</p>").encode()
        self.sql("INSERT INTO reports VALUES (?,?,?,?,?,?,?,?)",
                 (rid, sid, seq, kind, 1800000000000, "v1", hashlib.sha256(html).hexdigest(), html))
        return html

    def test_pragmas(self):
        with closing(db_open(self.path)) as second:
            for conn in (self.db, second):
                self.assertEqual([conn.execute("PRAGMA " + k).fetchone()[0] for k in
                                  ("foreign_keys", "recursive_triggers", "journal_mode", "synchronous")],
                                 [1, 1, "delete", 3])

    def test_catalog(self):
        ids = {x["id"] for x in self.req["krav"]}
        entries = catalog(self.db, DDL, ids)
        self.assertEqual(len(entries), 26)
        self.assertEqual(sum(len(v[-1]) for v in entries.values()), 162)
        for change in [DDL.replace("Bibliotek | Editor, start", "Bibliotek | "),
                       DDL.replace(" -- Original kommentar", ""),
                       DDL + "\nSELECT json_valid(note) FROM point_notes;"]:
            with self.assertRaises(ValueError):
                catalog(self.db, change, ids)
        storage_sections(self.db, SPEC, self.req, self.schema, page, table)
        for typ in ("BLOB", "TEXT"):
            with self.assertRaises(ValueError), self.db:
                self.sql("BEGIN")
                self.sql("ALTER TABLE messages ADD COLUMN undocumented " + typ)
                catalog(self.db, DDL, ids)

    def test_sealed(self):
        for name in ("template_revisions", "phases", "phase_points", "timers", "timer_anchors"):
            for action in ["UPDATE " + name + " SET rev_key='other'", "DELETE FROM " + name]:
                with self.assertRaises(sqlite3.IntegrityError):
                    self.sql(action)
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("INSERT INTO phases VALUES ('r1',4,4,1,'Extra',5)")
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("INSERT OR REPLACE INTO timers VALUES ('r1',1,1,1,'X','count_up','continue')")

        with self.db:
            self.sql("UPDATE templates SET visible=0")
            with self.assertRaises(sqlite3.IntegrityError):
                self.sql("INSERT OR REPLACE INTO template_revisions SELECT * FROM template_revisions")
            self.assertEqual(self.sql("SELECT count(*) FROM phases").fetchone(), (2,))

    def test_anchors(self):
        for option in ("missing_end", "invalid_target"):
            with self.assertRaises(sqlite3.IntegrityError), self.db:
                self.plan(2, **{option: True})
        self.assertEqual(self.sql("SELECT count(*) FROM phases").fetchone(), (2,))
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.sql("INSERT INTO timers VALUES ('r2',1,1,1,'X','count_up','continue')")
            self.sql("INSERT INTO timer_anchors VALUES ('r2',1,'end','phasepoint_due',1,NULL,0)")

    def test_shared_plan(self):
        with self.db:
            for sid in ("s1", "s2"):
                self.start(sid)
                self.finish(sid)
            self.plan(2)
            self.sql("UPDATE templates SET visible=0")
        for sid in ("s1", "s2"):
            with self.assertRaises(sqlite3.IntegrityError), self.db:
                self.sql("DELETE FROM template_revisions WHERE rev_key='r1'")
            with self.db:
                self.sql("DELETE FROM sessions WHERE session_id=?", (sid,))
        self.assertEqual(self.sql("SELECT count(*) FROM template_revisions").fetchone(), (2,))
        with self.db:
            self.sql("DELETE FROM template_revisions WHERE rev_key='r1'")
        self.assertEqual(self.sql("SELECT DISTINCT rev_key FROM timer_anchors").fetchall(), [("r2",)])
        self.assertEqual(self.sql("PRAGMA foreign_key_check").fetchall(), [])

    def validate_transfer(self, model, value):
        Draft202012Validator({"$defs": self.models, "$ref": "#/$defs/" + model}).validate(value)

    def test_export_history(self):
        """Read a small shared, hidden plan and its two journals back as D06 objects."""
        with self.db:
            for sid in ("s1", "s2"):
                self.start(sid)
                self.finish(sid)
            self.sql("UPDATE templates SET visible=0")
        self.db.row_factory = sqlite3.Row

        def rows(stmt, *args):
            return [dict(row) for row in self.sql(stmt, args)]

        revisions = []
        for rev in rows("SELECT DISTINCT r.* FROM template_revisions r JOIN sessions USING(rev_key)"):
            key = rev.pop("rev_key")
            phases = rows("SELECT phase_id AS id,order_id,enabled,title,duration_min FROM phases "
                          "WHERE rev_key=? ORDER BY order_id", key)
            for phase in phases:
                phase["enabled"] = bool(phase["enabled"])
                items = rows("SELECT point_id AS id,priority,enabled,type,name,description,expected_value,"
                             "reference,offset_min,requires_confirmation FROM phase_points "
                             "WHERE rev_key=? AND phase_id=?", key, phase["id"])
                for item in items:
                    item["attachments"] = []
                    for flag in ("enabled", "requires_confirmation"):
                        item[flag] = bool(item[flag])
                phase["items"] = items
                phase["attachments"] = []
            timers = rows("SELECT timer_id AS id,order_id,enabled,text,mode,pause_behavior FROM timers "
                          "WHERE rev_key=? ORDER BY order_id", key)
            for timer in timers:
                timer["enabled"] = bool(timer["enabled"])
                for anchor in rows("SELECT side,event,phase_id,point_id,offset_min FROM timer_anchors "
                                   "WHERE rev_key=? AND timer_id=?", key, timer["id"]):
                    side = anchor.pop("side")
                    timer[side] = anchor
            rev["plan"] = dict(schema_version=rev.pop("schema_version"), note=rev.pop("note"),
                               phases=phases, timers=timers, attachments=[])
            revisions.append(rev)
        sessions = []
        for session in rows("SELECT session_id,timezone,version,template_id,revision AS template_revision "
                            "FROM sessions JOIN template_revisions USING(rev_key) ORDER BY session_id"):
            sid = session.pop("session_id")
            events = rows("SELECT * FROM events WHERE session_id=? ORDER BY seq", sid)
            for event in events:
                payload = dict.fromkeys(self.models["Data"]["required"])
                payload.update(photos=[], reason=event.pop("reason"), delayed=event.pop("delayed"))
                if event["kind"] == "started":
                    payload.update(session)
                event.update(schema_version="2.1", payload=payload)
            self.assertEqual(events[-1]["kind"], "aborted")
            sessions.append(dict(session_id=sid, status="ended", events=events))
        package = dict(format="2.1", group="sessions", templates=revisions, sessions=sessions, settings=None)
        self.validate_transfer("Utveksling", package)
        self.assertEqual((len(revisions), len(sessions)), (1, 2))
        self.assertEqual(revisions[0]["plan"]["timers"][0]["end"]["point_id"], 4)
        for session in sessions:
            start = session["events"][0]["payload"]
            self.assertEqual((start["template_id"], start["template_revision"]),
                             (revisions[0]["template_id"], revisions[0]["revision"]))

    def test_open(self):
        self.start()
        for kind in [None, "paused"]:
            if kind:
                self.event(kind)
            for stmt in ["INSERT INTO sessions VALUES ('s2','r1','Europe/Oslo','v')",
                         "DELETE FROM sessions", "UPDATE sessions SET rev_key='bad'"]:
                with self.assertRaises(sqlite3.IntegrityError):
                    self.sql(stmt)
        self.assertNotIn("status", [r[1] for r in self.sql("PRAGMA table_info(sessions)")])

    def test_rollback(self):
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.start()
            self.event("paused", seq=9)
        with closing(db_open(self.path)) as db:
            for name in ("sessions", "events"):
                self.assertEqual(db.execute("SELECT count(*) FROM "+name).fetchone(), (0,))

    def test_journal_guards(self):
        self.start()
        for stmt in ("DELETE FROM events", "UPDATE events SET at_ms=0"):
            with self.assertRaises(sqlite3.IntegrityError):
                self.sql(stmt)
        for bad in [dict(point_id=90), dict(attempt=2), dict(phase_id=2), dict(due_ms=None)]:
            with self.assertRaises(sqlite3.IntegrityError):
                self.event("confirmed", **dict(dict(phase_id=1, attempt=1, point_id=4, due_ms=30), **bad))
        self.finish()
        with self.assertRaises(sqlite3.IntegrityError):
            self.event("paused")

    def test_attempts(self):
        self.start()
        for i in (1, 2):
            if i == 2:
                self.event("phase_opened", phase_id=1, attempt=i)
            self.event("confirmed", phase_id=1, attempt=i, point_id=4, due_ms=120000)
            with self.assertRaises(sqlite3.IntegrityError):
                self.event("skipped", phase_id=1, attempt=i, point_id=4, due_ms=120000, reason="skip")
            if i == 1:
                self.event("phase_closed", phase_id=1, attempt=1, reason="next")
                self.event("phase_opened", phase_id=2, attempt=1)
                self.event("phase_closed", phase_id=2, attempt=1, reason="back")
        self.finish(attempt=2)
        self.assertEqual(self.sql("SELECT count(*) FROM events WHERE kind='confirmed'").fetchone(), (2,))

    def test_details(self):
        self.start()
        target = dict(phase_id=1, attempt=1, point_id=4, due_ms=123000)
        with self.assertRaises(sqlite3.IntegrityError):
            self.event("noted", **target)
        self.sql("INSERT INTO point_notes VALUES ('s',3,'Tilsett humle nå')")
        self.event("noted", **target)
        self.sql("INSERT INTO operator_actions VALUES ('s',4,'confirm','applied')")
        self.event("operator_action", source="operator", request_id="k1", **target)
        self.event("confirmed", **target)
        self.sql("INSERT INTO operator_actions VALUES ('s',6,'confirm','ignored')")
        self.event("operator_action", source="operator", request_id="k2", **target)
        self.event("paused")
        self.sql("INSERT INTO restorations VALUES ('s',8,'b1','journal','paused',5000,'previous','v1')")
        self.event("state_restored", **target)
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("INSERT INTO restorations VALUES ('s',9,'b1','journal','paused',5000,'previous','v1')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("DELETE FROM point_notes")
        self.event("resumed")
        end = self.finish()
        self.report("a", end)
        self.db.commit()
        self.assertEqual(self.sql("SELECT count(*) FROM events WHERE kind='confirmed'").fetchone(), (1,))
        self.assertEqual(self.sql("PRAGMA foreign_key_check").fetchall(), [])
        with self.db:
            self.sql("DELETE FROM sessions")
        for child in ("point_notes", "operator_actions", "restorations"):
            self.assertEqual(self.sql("SELECT count(*) FROM "+child).fetchone(), (0,))

    def test_terminal_job(self):
        for sid in END:
            self.start(sid)
            with self.assertRaises(sqlite3.IntegrityError):
                self.job(sid, 1)
            self.report("i"+sid, 2, sid, "interim")
            self.event("phase_closed", sid, phase_id=1, attempt=1, reason="end")
            end = self.event(sid, sid, reason="feil" if sid == "interrupted" else None)
            with self.assertRaises(sqlite3.IntegrityError):
                self.job(sid, 1)
            self.job(sid, end)
            with self.assertRaises(sqlite3.IntegrityError):
                self.job(sid, end)
            self.report(sid, end, sid)

    def test_report(self):
        self.start()
        end = self.finish()
        self.sql("UPDATE final_jobs SET state='failed',error_code='storage',error_message='Full'")
        with self.assertRaises(sqlite3.IntegrityError):
            self.report("x", end)
        self.sql("UPDATE final_jobs SET state='pending',error_code=NULL,error_message=NULL")
        body = self.report("a", end)
        self.report("b", end, kind="historical")
        self.assertEqual(self.sql("SELECT state FROM final_jobs").fetchone(), ("ready",))
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("UPDATE reports SET generated_ms=0")
        self.assertEqual(self.sql("SELECT html FROM reports WHERE report_id='a'").fetchone(), (body,))
        self.sql("DELETE FROM reports WHERE report_id='a'")
        self.assertEqual(self.sql("SELECT state FROM final_jobs").fetchone(), ("removed",))
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("UPDATE final_jobs SET state='pending'")
        self.assertEqual(self.sql("SELECT report_id FROM reports").fetchall(), [("b",)])

    def test_archived_time(self):
        """Illustrate R09 at the two distinct Oslo instants labelled 02:30."""
        self.start()
        end = self.finish()
        stamp = int(datetime(2026, 10, 25, 0, 30, tzinfo=timezone.utc).timestamp()) * 1000 + 123
        self.db.row_factory = sqlite3.Row
        names = set()
        for rid, ms in (("r1", stamp), ("r2", stamp + 3600000), ("r3", stamp + 3600000)):
            instant = datetime.fromtimestamp(ms / 1000, ZoneInfo("Europe/Oslo"))
            visible = instant.isoformat(timespec="milliseconds")
            body = ("<!doctype html><meta charset=utf-8><time>" + visible + "</time>").encode()
            self.sql("INSERT INTO reports VALUES (?,?,?,?,?,?,?,?)",
                     (rid, "s", end, "historical", ms, "v1", hashlib.sha256(body).hexdigest(), body))
            row = dict(self.sql("SELECT reports.*,timezone FROM reports JOIN sessions USING(session_id) "
                                "WHERE report_id=?", (rid,)).fetchone())
            saved = row.pop("html")
            self.assertEqual(hashlib.sha256(saved).hexdigest(), row["digest"])
            dt = datetime.fromtimestamp(row["generated_ms"] / 1000, ZoneInfo(row["timezone"]))
            self.assertIn(dt.isoformat(timespec="milliseconds").encode(), saved)
            row["filename"] = (dt.strftime("%Y-%m-%d_%H-%M-%S.") + f"{ms % 1000:03d}"
                               + dt.strftime("%z") + "_" + rid + ".html")
            self.validate_transfer("Rapport", row)
            names.add(row["filename"])
        self.assertEqual(names, {"2026-10-25_02-30-00.123+0200_r1.html",
                                 "2026-10-25_02-30-00.123+0100_r2.html",
                                 "2026-10-25_02-30-00.123+0100_r3.html"})

    def test_delete_scope(self):
        with self.db:
            for sid in ("a", "b"):
                self.start(sid)
                self.report(sid, self.finish(sid), sid)
            self.sql("DELETE FROM sessions WHERE session_id='a'")
        for name in ("sessions", "events", "final_jobs", "reports"):
            self.assertEqual(self.sql("SELECT DISTINCT session_id FROM "+name).fetchall(), [("b",)])
        self.assertTrue(checked_idle(self.db))

    def test_receipts(self):
        args = ("q", "user", "a"*64, "ignored", "s", 1)
        stmt = "INSERT INTO command_receipts(request_id,actor_key,request_hash,result,resource_id,revision) VALUES (?,?,?,?,?,?)"
        self.sql(stmt, args)
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql(stmt, args)
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql(stmt, ("q2", "user", "b"*64, "failed", None, None))

    def asset(self, key="m", owner=None, rev=1, mime="image/jpeg", body=b"test", url=None):
        # Synthetic bytes exercise storage, not file decoding.
        if rev == 1:
            self.sql("INSERT INTO media_assets VALUES (?,?,?,0)", (key, owner, "Pumpe"))
        digest = hashlib.sha256(body).hexdigest() if body is not None else None
        filename = "pumpe." + mime.split("/")[1] if mime else None
        self.sql("INSERT INTO media_revisions VALUES (?,?,42,?,?,?,?,?)",
                 (key, rev, filename, mime, digest, body, url))

    def bindings(self, rev, media_rev=1):
        key = "r" + str(rev)
        self.sql("INSERT INTO template_media VALUES (?,1,'Plan','m',?)", (key, media_rev))
        self.sql("INSERT INTO phase_media VALUES (?,1,1,'Fase','m',?)", (key, media_rev))
        self.sql("INSERT INTO phase_point_media VALUES (?,1,4,1,'Punkt','m',?)", (key, media_rev))

    def test_procedure_levels(self):
        with self.db:
            self.asset()
            self.plan(2, media_rev=1)
        for name in ("template_media", "phase_media", "phase_point_media"):
            self.assertEqual(self.sql("SELECT position FROM " + name).fetchall(), [(1,)])
            for stmt in ("DELETE FROM " + name, "UPDATE " + name + " SET position=2",
                         "INSERT INTO " + name + " SELECT * FROM " + name):
                with self.assertRaises(sqlite3.IntegrityError), self.db:
                    self.sql(stmt)
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.sql("INSERT INTO template_media VALUES ('r1',2,'Ny','m',1)")
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.sql("INSERT INTO phase_point_media VALUES ('missing',1,99,1,'X','m',1)")
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.sql("INSERT INTO template_media VALUES ('missing',1,'X','m',1)")
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.sql("INSERT INTO template_media VALUES ('r3',1,'X','m',1)")
            self.sql("INSERT INTO template_media VALUES ('r3',1,'Y','m',1)")
        self.assertEqual(self.sql("PRAGMA foreign_key_check").fetchall(), [])

    def test_media_history(self):
        with self.db:
            self.asset(body=b"original")
            self.plan(2, media_rev=1)
            self.start(k="r2")
            self.finish()
            self.asset(rev=2, body=b"new")
            self.plan(3, media_rev=2)
            self.sql("UPDATE templates SET visible=0")
        for stmt in ("UPDATE media_revisions SET content=x'23'",
                     "DELETE FROM media_revisions WHERE revision=1",
                     "DELETE FROM template_revisions WHERE rev_key='r2'",
                     "INSERT OR REPLACE INTO media_revisions SELECT * FROM media_revisions"):
            with self.assertRaises(sqlite3.IntegrityError), self.db:
                self.sql(stmt)
        self.assertEqual(self.sql("SELECT content FROM sessions JOIN phase_point_media USING(rev_key) "
                                  "JOIN media_revisions USING(media_id,revision)").fetchone(), (b"original",))
        with self.db:
            self.sql("DELETE FROM sessions")
            self.sql("DELETE FROM template_revisions WHERE rev_key='r2'")
            self.assertEqual(self.sql("SELECT count(*) FROM media_revisions").fetchone(), (2,))
            self.sql("DELETE FROM media_revisions WHERE revision=1")
        self.assertEqual(self.sql("SELECT content FROM media_revisions").fetchall(), [(b"new",)])

    def test_media_types(self):
        self.asset("link", mime=None, body=None, url="https://example.org/pumpe")
        for mime in ("image/jpeg", "image/png", "image/webp", "video/mp4", "video/webm", "application/pdf"):
            self.asset(mime.split("/")[1], mime=mime)
        self.db.commit()
        for change in (dict(mime="text/html"), dict(body=b""), dict(url="https://example.org"),
                       dict(body=None, mime=None, url="file:///tmp/test"), dict(body=None)):
            with self.assertRaises(sqlite3.IntegrityError), self.db:
                self.asset("bad", **change)
        self.assertEqual(self.sql("SELECT count(*) FROM media_revisions").fetchone(), (7,))

    def attach(self, key="photo", seq=3, sid="s", position=1):
        self.asset(key, owner=sid, body=b"private")
        self.sql("INSERT INTO note_media VALUES (?,?,?,'Skum',?,1)", (sid, seq, position, key))

    def photo_note(self):
        self.sql("INSERT INTO point_notes VALUES ('s',3,'Skum')")
        self.attach()
        self.attach("photo2", position=2)
        self.event("noted", phase_id=1, attempt=1, point_id=4, due_ms=30000, request_id="note1")
        self.sql("INSERT INTO command_receipts(request_id,actor_key,request_hash,result,resource_id,revision) "
                 "VALUES ('note1','brewer',?,'applied','s',3)", ("a"*64,))

    def test_note_photos(self):
        with self.db:
            self.asset()
            self.start()
            self.photo_note()
        for stmt in ("DELETE FROM note_media", "UPDATE note_media SET title='changed'",
                     "DELETE FROM media_revisions WHERE media_id='photo'",
                     "DELETE FROM media_assets WHERE media_id='photo'"):
            with self.assertRaises(sqlite3.IntegrityError), self.db:
                self.sql(stmt)
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.attach("late", position=3)
        self.assertEqual(self.sql("SELECT seq,position FROM note_media ORDER BY position").fetchall(), [(3,1),(3,2)])
        with self.db:
            self.finish()
            self.sql("DELETE FROM sessions")
        self.assertEqual(self.sql("SELECT media_id FROM media_revisions").fetchall(), [("m",)])
        self.assertEqual(self.sql("PRAGMA foreign_key_check").fetchall(), [])

    def test_private_scope(self):
        with self.db:
            self.asset()
            self.start()
            self.photo_note()
            self.finish()
            self.start("other")
        for key in ("m", "photo"):
            with self.assertRaises(sqlite3.IntegrityError), self.db:
                self.sql("INSERT INTO point_notes VALUES ('other',3,'test')")
                self.sql("INSERT INTO note_media VALUES ('other',3,1,'Test',?,1)", (key,))
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.sql("INSERT INTO template_media VALUES ('r2',1,'X','photo',1)")
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.asset("wrong", owner="other", mime="video/mp4")
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.sql("UPDATE media_assets SET session_id=NULL WHERE media_id='photo'")

    def test_orphan_photo(self):
        with self.db:
            self.start()
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.asset("orphan", owner="s")
        self.assertEqual(self.sql("SELECT count(*) FROM media_assets").fetchone(), (0,))

    def test_photo_rollback(self):
        with self.db:
            self.start()
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.photo_note()
            self.event("paused", seq=15)
        for name in ("media_assets", "media_revisions", "note_media", "point_notes", "command_receipts"):
            self.assertEqual(self.sql("SELECT count(*) FROM " + name).fetchone(), (0,))
        self.assertEqual(self.sql("SELECT max(seq) FROM events").fetchone(), (2,))

    def test_media_package(self):
        """In-memory design example, not an importer, extractor or decoder for user files."""
        self.db.row_factory = sqlite3.Row
        with self.db:
            self.asset()
            self.plan(2, media_rev=1)
        binding = dict(media_id="m", revision=1, position=1, title="Plan")
        phase = dict(id=1, order_id=1, title="Kok", duration_min=60, enabled=True,
                     attachments=[dict(binding, title="Fase")], items=[])
        plan = dict(schema_version="2.1", note="", phases=[phase], timers=[], attachments=[binding])
        document = dict(template_id="t", revision=1, saved_ms=1, name="IPL", plan=plan)
        data = dict(format="2.1", group="templates", templates=[document], sessions=[], settings=None)
        original = dict(self.sql("SELECT media_id,revision,session_id,name,saved_ms,filename,mime,"
                                 "length(content) AS size_bytes,digest,url FROM media_assets "
                                 "JOIN media_revisions USING(media_id)").fetchone())
        files = {"data.json": json.dumps(data).encode(), "media/m/1.bin": b"test"}
        manifest = dict(format="2.1", group="templates", document="json", media=[original], reports=[],
                        document_digest=hashlib.sha256(files["data.json"]).hexdigest())
        self.validate_transfer("Mediepakke", manifest)
        self.validate_transfer("Utveksling", data)

        def check(entries):
            stream = BytesIO()
            with ZipFile(stream, "w") as archive:
                for name, content in entries.items():
                    archive.writestr(name, content)
            with ZipFile(stream) as archive:
                meta = json.loads(archive.read("manifest.json"))
                self.validate_transfer("Mediepakke", meta)
                expected = {"manifest.json", "data.json"}
                target = archive.read("data.json")
                if hashlib.sha256(target).hexdigest() != meta["document_digest"]:
                    raise ValueError("document")
                package = json.loads(target)
                self.validate_transfer("Utveksling", package)
                needed = set()
                for entry in package["templates"]:
                    for obj in [entry["plan"], *entry["plan"]["phases"],
                                *(p for f in entry["plan"]["phases"] for p in f["items"])]:
                        positions = set()
                        for ref in obj["attachments"]:
                            if ref["position"] in positions:
                                raise ValueError("position")
                            positions.add(ref["position"])
                            needed.add((ref["media_id"], ref["revision"]))
                for item in meta["media"]:
                    key = (item["media_id"], item["revision"])
                    if key not in needed:
                        raise ValueError("extra or duplicate")
                    needed.remove(key)
                    if item["url"] is None:
                        key_path = f"media/{key[0]}/{key[1]}.bin"
                        expected.add(key_path)
                        if key_path not in archive.namelist():
                            raise ValueError("missing")
                        body = archive.read(key_path)
                        if (hashlib.sha256(body).hexdigest() != item["digest"]
                                or len(body) != item["size_bytes"]):
                            raise ValueError("content")
                if needed or sorted(archive.namelist()) != sorted(expected):
                    raise ValueError("inventory")
                return package

        files["manifest.json"] = json.dumps(manifest).encode()
        self.assertEqual(check(files), data)
        for change in ({"media/m/1.bin": b"fail"}, {"media/other/1.bin": b"extra"},
                       {"data.json": b"{}"}, {"manifest.json": json.dumps(dict(manifest, media=[]))},
                       {"manifest.json": json.dumps(dict(manifest, media=[original, original]))}):
            with self.assertRaises(ValueError):
                check({**files, **change})
        del files["media/m/1.bin"]
        with self.assertRaisesRegex(ValueError, "missing"):
            check(files)

    def test_media_stream(self):
        body = b"abc123" * 100000
        with self.db:
            self.asset("clip", mime="video/mp4", body=body)
        row, digest = self.sql("SELECT rowid,digest FROM media_revisions").fetchone()
        sha = hashlib.sha256()
        parts = 0
        with self.db.blobopen("media_revisions", "content", row, readonly=True) as blob:
            while data := blob.read(65536):
                sha.update(data)
                parts += 1
            blob.seek(99999)
            self.assertEqual(blob.read(1024), body[99999:101023])
        self.assertGreater(parts, 1)
        self.assertEqual(sha.hexdigest(), digest)

    def test_media_backup(self):
        with self.db:
            self.asset()
            self.plan(2, media_rev=1)
            self.start(k="r2")
            self.photo_note()
            self.finish()
        with closing(db_open(self.path.with_name("snapshot.sqlite"))) as copy:
            copy.executescript(DDL)
            copy_idle(self.lock, self.db, copy)
            with self.db:
                self.sql("DELETE FROM sessions")
                self.asset(rev=2)
            copy_idle(self.lock, copy, self.db)
        self.assertEqual(self.sql("SELECT count(*) FROM note_media").fetchone(), (2,))
        self.assertEqual(self.sql("SELECT count(*) FROM template_media").fetchone(), (1,))
        self.assertEqual(self.sql("SELECT media_id, revision FROM media_revisions ORDER BY 1").fetchall(),
                         [("m", 1), ("photo", 1), ("photo2", 1)])
        for data, digest in self.sql("SELECT content,digest FROM media_revisions"):
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest)

    def test_backup_gate(self):
        with reserve(self.lock, self.db):
            with self.assertRaisesRegex(ValueError, "opptatt"), reserve(self.lock, self.db):
                self.start()
        self.sql("INSERT INTO sessions VALUES ('s','r1','Europe/Oslo','v')")
        for kind in (None, "started", "paused"):
            if kind:
                self.event(kind)
            with self.assertRaisesRegex(ValueError, "aktiv"), reserve(self.lock, self.db):
                self.fail("open session")

    def test_backup_restore(self):
        self.start()
        body = self.report("r1", self.finish())
        self.db.commit()
        with closing(db_open(self.path.with_name("copy.sqlite"))) as copy:
            copy.executescript(DDL)
            copy_idle(self.lock, self.db, copy)
            with self.db:
                self.plan(2)
                self.sql("DELETE FROM sessions")
            copy_idle(self.lock, copy, self.db)
        self.assertEqual(self.sql("SELECT revision FROM template_revisions").fetchall(), [(1,)])
        self.assertEqual(self.sql("SELECT html,digest FROM reports").fetchone(),
                         (body, hashlib.sha256(body).hexdigest()))

    def test_restore_rejected(self):
        with closing(db_open(self.path.with_name("other.sqlite"))) as other:
            other.executescript(DDL)
            self.start()
            for paused in (False, True):
                if paused:
                    self.event("paused")
                self.db.commit()
                for src, dst in [(self.db, other), (other, self.db)]:
                    with self.assertRaises(ValueError):
                        copy_idle(self.lock, src, dst)
            self.assertEqual(self.sql("SELECT count(*) FROM sessions").fetchone(), (1,))
            self.assertEqual(other.execute("SELECT count(*) FROM sessions").fetchone(), (0,))


if __name__ == "__main__":
    unittest.main()
