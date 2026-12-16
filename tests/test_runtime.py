"""P1a through the same service entry points as the adapter, using disposable files."""
import asyncio
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "custom_components"), str(ROOT / "tools")]

from bryggedagsassistent import checks, storage
from bryggedagsassistent.contracts import VERSION, Fault
from bryggedagsassistent.service import Service
from bryggedagsassistent.worker import Worker
from controls import read_controls, validate_report
from design import SPEC, read_sources

IPL = (HERE / "ipl-1.0.json").read_bytes()
CLIENT = dict(api=1, panel_version=VERSION)
NOW = 1_800_000_000_000


class Rig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.schema = read_controls(SPEC), read_sources()[2]

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "test.sqlite"
        self.now = NOW
        self.n = 0
        self.open(create=True)
        self.addCleanup(lambda: self.s.close())
        self.plan = self.call("import", IPL)["candidate"]

    def open(self, **kwargs):
        if hasattr(self, "s"):
            self.s.close()
        self.s = Service(self.file, clock=lambda: self.now, monotonic=lambda: self.now, **kwargs)
        for name in ("A", "B"):
            self.assertTrue(self.call("hello", CLIENT, name)["compatible"])

    def call(self, op, data=None, client="A", **opts):
        return self.s.call(client, client, True, op, data, **opts)

    def request(self):
        self.n += 1
        return "r" + str(self.n)

    def publish(self):
        self.saved = self.call("publish", dict(operation="import", request_id=self.request(), name="IPL",
                                               template_id=None, base_revision=None, candidate=self.plan))
        self.tid = self.saved["resource_id"]
        self.start = dict(request_id=self.request(), template_id=self.tid,
                          template_revision=1, draft_choice="clean")

    def begin(self):
        self.publish()
        self.started = self.call("start", self.start)
        self.assertEqual(self.started["receipt"]["result"], "applied", self.started)
        self.sid = self.started["receipt"]["resource_id"]

    def data(self, action, point=None, **opts):
        run = self.s.current
        data = dict(action=action, request_id=self.request(), session_id=self.sid, revision=run.revision,
                    phase_id=run.pid, attempt=1, point_id=point, note="Måling" if action == "note" else None,
                    photos=[], confirmed=action in ("next", "end"))
        return dict(data, **opts)

    def cmd(self, action, point=None, client="A", **opts):
        return self.call("command", self.data(action, point, **opts), client)

    def view(self):
        return self.s.snapshot("A")["active"]

    def log(self):
        return self.call("history", dict(session_id=self.sid))

    def msg(self):
        return self.s.db.execute("SELECT count(*) FROM command_receipts").fetchone()[0]

    def simple(self):
        self.plan["timers"] = []
        self.plan["phases"] = [self.plan["phases"][0]]
        first = self.plan["phases"][0]
        first["items"] = first["items"][:2]
        return first


class Plans(Rig):
    def test_ipl(self):
        rows = self.plan["phases"]
        self.assertEqual((len(rows), sum(len(p["items"]) for p in rows), sum(p["enabled"] for p in rows)),
                         (15, 87, 12))
        self.assertEqual([t["id"] for t in self.plan["timers"] if t["enabled"]], [1, 2, 3, 4])
        self.publish()
        loaded = self.call("plan", dict(template_id=self.tid, revision=1))
        self.assertEqual(loaded["plan"], self.plan)
        self.assertEqual(self.call("plans"), [dict(template_id=self.tid, revision=1, name="IPL")])

    def test_short_and_full(self):
        source = json.loads(IPL)
        source["timers"] = source["timers"][:4]
        source["timers"][3]["order_id"] = 15
        for phase in source["phases"]:
            rows = phase["items"]
            for i in range(len(rows)+1, 16):
                rows.append(dict(source["phases"][0]["items"][0], enabled=False, order_id=i,
                                 id=f"{phase['id']}_{i:02}", name=""))
        result = self.call("import", json.dumps(source).encode())
        self.assertEqual(sum(len(p["items"]) for p in result["candidate"]["phases"]), 225)
        self.assertEqual(result["candidate"]["timers"][-1]["order_id"], 4)
        self.assertTrue(any("15 → 4" in row["message"] for row in result["changes"]))

    def test_reject_file(self):
        for raw in (b"{}", b"[]", b'{"x":1,"x":2}', b"null", b"\xff", IPL+IPL,
                    b" "*(5242880+1), IPL.replace(b'"1.0"', b'"0.9.1"', 1)):
            self.assertIn("code", self.call("import", raw))
        for change in (dict(enabled=1), dict(id="02_01"), dict(name="a"*256),
                       dict(time=dict(reference="wrong", offset_min=0)), dict(extra=3)):
            source = json.loads(IPL)
            source["phases"][0]["items"][0].update(change)
            self.assertEqual(self.call("import", json.dumps(source).encode())["code"], "invalid")
        self.assertFalse(self.call("plans"))

    def test_order_and_limits(self):
        p = self.simple()
        a, b = p["items"]
        a.update(priority=2, offset_min=50)
        b.update(priority=1, reference="phase_end", offset_min=-10, requires_confirmation=True)
        p["duration_min"] = 60
        self.begin()
        self.assertEqual([i["point"]["id"] for i in self.view()["points"]], [2, 1])
        self.assertEqual(self.cmd("confirm", 1)["result"], "rejected")
        self.assertEqual(self.view()["confirm_point_id"], 2)

    def test_bad_candidate(self):
        for change in (dict(duration_min=42.0), dict(duration_min=-1), dict(enabled=1),
                       dict(duration_min=1441), dict(unknown=True), dict(title=" ")):
            p = deepcopy(self.plan)
            p["phases"][0].update(change)
            out = self.call("publish", dict(operation="import", request_id=self.request(), name="IPL",
                                           template_id=None, base_revision=None, candidate=p))
            self.assertEqual(out["code"], "invalid")
        self.assertFalse(self.call("plans"))

    def test_draft(self):
        self.publish()
        mark = dict(template_id=self.tid, base_revision=1, dirty=True)
        self.assertEqual(self.call("draft", mark), mark)
        result = self.call("start", self.start, "B")
        self.assertFalse(result["control"]["allowed"])
        self.assertIsNone(self.s.current)
        self.plan["phases"][0]["duration_min"] = 42
        save = dict(operation="save", template_id=self.tid, base_revision=1, request_id=self.request(),
                    name=None, candidate=self.plan)
        self.assertEqual(self.call("publish", save)["revision"], 2)
        self.assertEqual(self.call("publish", dict(save, request_id=self.request()), "B")["code"], "conflict")
        self.assertEqual(self.call("start", dict(self.start, request_id=self.request()))["receipt"]["result"],
                         "rejected")
        start = dict(self.start, template_revision=2, draft_choice="saved", request_id=self.request())
        self.call("start", start)
        self.assertEqual(self.view()["phase_end_ms"] - self.now, 42 * 60000)
        self.assertEqual(self.call("draft", dict(mark, base_revision=2), "B")["code"], "conflict")
        self.assertEqual(self.call("publish", dict(save, request_id=self.request()))["code"], "conflict")


class Journal(Rig):
    def innmesk(self):
        self.begin()
        self.cmd("next")
        self.now += 77000
        self.assertEqual(self.view()["points"][0]["due_ms"] - self.now, 463000)
        self.note = "Måling: æøå\n" * 40
        self.cmd("note", 1, note=self.note)

    def test_restore_running(self):
        self.innmesk()
        self.now += 126000
        self.open(boot="new")
        self.assertEqual(self.view()["last_note"]["payload"]["note"], self.note)
        self.assertEqual(self.view()["session_id"], self.sid)
        self.assertEqual(self.view()["points"][0]["due_ms"] - self.now, 337000)
        last = self.log()[-1]
        self.assertEqual(last["payload"]["restored"]["elapsed_ms"], 203000)
        self.assertEqual((last["kind"], last["phase_id"], last["attempt"], last["point_id"],
                          last["payload"]["restored"]["delta_ms"]), ("state_restored", 2, 1, 1, -337000))
        self.open(boot="new")
        self.call("subscribe", client="B")
        self.assertEqual(self.log()[-1], last)
        self.open(boot="later")
        self.assertEqual(len([e for e in self.log() if e["kind"] == "state_restored"]), 2)

    def test_restore_zero_and_absent(self):
        phase = self.simple()
        self.begin()
        self.now = self.view()["points"][0]["due_ms"]
        self.open()
        event = self.log()[-1]
        self.assertEqual(event["kind"], "state_restored")
        self.assertEqual(event["payload"]["restored"]["delta_ms"], 0)
        self.assertEqual(event["point_id"], 1)
        self.cmd("end")
        phase["items"] = []
        self.begin()
        self.now += 60000
        self.open()
        event = self.log()[-1]
        self.assertEqual(event["kind"], "state_restored")
        self.assertEqual(event["payload"]["restored"]["relation"], "none")
        self.assertIsNone(event["payload"]["restored"]["delta_ms"])
        self.assertIsNone(event["due_ms"])
        self.assertIsNone(event["point_id"])

    def test_restore_paused(self):
        self.innmesk()
        self.cmd("pause")
        self.now += 126000
        self.open()
        v = self.view()
        self.assertEqual(v["status"], "paused")
        self.assertIsNone(v["confirm_point_id"])
        self.assertEqual(v["last_note"]["payload"]["note"], self.note)
        self.assertEqual(self.log()[-1]["payload"]["restored"]["elapsed_ms"], 77000)
        self.assertEqual(self.log()[-1]["payload"]["restored"]["delta_ms"], -463000)
        self.assertEqual(self.cmd("confirm", 2, "B")["result"], "rejected")
        self.assertEqual(self.cmd("next")["result"], "rejected")
        self.cmd("resume")
        self.assertEqual(self.view()["points"][0]["due_ms"] - self.now, 463000)

    def test_auto_and_manual(self):
        self.begin()
        self.now += 601000
        self.open()
        self.s.tick()
        reached = [e for e in self.log() if e["kind"] == "reached"]
        self.assertEqual([e["point_id"] for e in reached], [2])
        self.assertTrue(reached[0]["payload"]["delayed"])
        self.assertEqual(self.view()["status"], "waiting_event")
        self.assertEqual(self.view()["confirm_point_id"], 1)
        self.assertEqual(self.view()["phase_id"], 1)

    def test_retry_and_buttons(self):
        self.begin()
        payload = self.data("confirm", 1)
        self.call("command", payload)
        self.assertEqual(self.log()[-1]["at_ms"] - self.log()[-1]["due_ms"], -120000)
        n = len(self.log())
        self.assertTrue(self.call("command", payload)["replayed"])
        self.assertEqual(self.call("command", dict(payload, point_id=3))["code"], "conflict")
        self.assertEqual(self.call("command", payload, "B")["code"], "conflict")
        self.assertEqual(len(self.log()), n)
        self.now += 65
        self.assertEqual(self.cmd("confirm", 3, "B")["result"], "ignored")
        self.now += 23
        self.assertEqual(self.cmd("note", 2)["result"], "applied")
        self.now = NOW + 1999
        self.assertEqual(self.cmd("confirm", 3)["result"], "ignored")
        self.now += 1
        self.assertEqual(self.cmd("confirm", 3, "B")["result"], "applied")
        self.assertEqual(self.view()["confirm_point_id"], 4)
        self.now += 2000
        self.assertEqual(self.cmd("confirm", 4, attempt=2)["result"], "rejected")
        self.assertEqual(self.view()["confirm_point_id"], 4)

    def test_ipl_completion(self):
        self.begin()
        for pid in (1,2,3,4,5,6,7,9,10,11,12,13):
            self.assertEqual(self.view()["phase_id"], pid)
            self.now += 3000
            if pid == 7:
                self.assertEqual(self.view()["timers"][1]["value_ms"], 90 * 60000 - 3000)
            self.assertEqual(self.cmd("next")["result"], "applied")
        self.open()
        self.assertEqual(self.call("close_status", dict(session_id=self.sid))["status"], "completed")
        self.assertEqual(self.log()[-1]["kind"], "finished")

    def test_timer_pair(self):
        for mode in ("continue", "follow_pause"):
            t = deepcopy(self.plan["timers"][3])
            t.update(id=len(self.plan["timers"])+1, order_id=len(self.plan["timers"])+1, pause_behavior=mode)
            self.plan["timers"].append(t)
        self.begin()
        self.now += 180000
        self.cmd("pause")
        self.now += 60000
        self.open()
        self.now += 60000
        self.cmd("resume")
        self.now += 180000
        self.assertEqual([r["value_ms"] for r in self.view()["timers"][-2:]], [480000, 360000])

    def test_both_countdowns(self):
        sample = self.plan["timers"][0]
        phase = self.simple()
        phase["duration_min"] = 10
        start = dict(event="phase_start_actual", phase_id=1, point_id=None, offset_min=1)
        end = dict(event="phase_end_effective", phase_id=1, point_id=None, offset_min=-1)
        for i, behaviour in enumerate(("continue", "follow_pause"), 1):
            self.plan["timers"].append(dict(sample, id=i, order_id=i, start=start, end=end,
                mode="count_down", pause_behavior=behaviour))
        self.plan["timers"].append(dict(sample, id=3, order_id=3, start=start,
            end=dict(end, event="phase_end_actual"), mode="count_down"))
        self.begin()
        self.now += 300000
        self.assertEqual([r["value_ms"] for r in self.view()["timers"]], [240000, 240000, None])
        self.cmd("pause")
        self.now += 120000
        self.open()
        self.assertEqual([r["value_ms"] for r in self.view()["timers"]], [120000, 240000, None])
        self.cmd("resume")
        self.now += 300000
        self.assertEqual([r["value_ms"] for r in self.view()["timers"]], [-180000, -60000, None])

    def test_tick_once(self):
        phase = self.simple()
        phase["items"][0].update(offset_min=-1, requires_confirmation=False)
        self.begin()
        self.assertEqual(self.view()["points"][0]["state"], "reached")
        self.now += 181000
        self.s.tick()
        total = self.s.db.total_changes
        for _ in range(3):
            self.s.tick()
        self.assertEqual(total, self.s.db.total_changes)
        self.assertEqual(sum(e["kind"]=="reached" for e in self.log()), 2)
        self.assertFalse(self.log()[-1]["payload"]["delayed"])

    def test_two_terminals(self):
        self.simple()
        self.begin()
        self.assertEqual(self.cmd("next", confirmed=False)["result"], "rejected")
        self.now += 2000
        self.cmd("next")
        self.assertEqual(self.log()[-1]["kind"], "finished")
        previous = self.log()
        self.begin()
        self.cmd("pause")
        end = self.data("end")
        self.call("command", end)
        self.open()
        self.assertTrue(self.call("command", end)["replayed"])
        self.assertEqual(self.log()[-1]["kind"], "aborted")
        self.assertEqual(self.call("history", dict(session_id=previous[0]["session_id"])), previous)
        self.assertEqual(self.s.db.execute("SELECT count(*) FROM final_jobs WHERE state='pending'").fetchone()[0], 2)
        self.assertIsNone(self.view())
        self.assertEqual(self.call("subscribe")["last_close"]["status"], "ended")
        self.assertEqual(len(self.call("archive")), 2)


class Integrity(Rig):
    def test_operation_matrix(self):
        self.simple()
        self.begin()
        entry = dict(session_id=self.sid)
        template = dict(template_id=self.tid, revision=1)
        self.assertIn("plan", self.call("plan", template))
        self.assertEqual(self.call("close_status", entry)["code"], "conflict")
        self.cmd("end")
        self.assertEqual(self.call("close_status", entry)["report_state"], "pending")
        self.assertEqual(self.call("history", dict(session_id="unknown"))["code"], "conflict")
        self.assertEqual(self.call("plan", dict(template, revision=2))["code"], "conflict")
        for op in self.s.contracts.routes:
            with self.subTest(op=op):
                self.assertEqual(self.s.call("guest", "user", False, op, {})["code"], "forbidden")
                self.assertTrue(self.call("hello", CLIENT, "B")["compatible"])
                bad = b"invalid" if op == "import" else {"unknown": True}
                self.assertEqual(self.call(op, bad, "B")["code"], "invalid")

    def test_checks_and_lease(self):
        self.publish()
        report = self.call("inspect")
        validate_report(report, self.cfg, self.schema, 3, "inspect")
        self.assertEqual(len(report["checks"]), 8)
        for owner in ("backup", "restore", "maintenance"):
            self.s.owner = owner
            self.assertEqual(self.call("start", self.start)["code"], "conflict")
        self.s.owner = "free"
        with patch.object(checks.shutil, "disk_usage", return_value=(1000, 995, 5)):
            ctrl = self.call("start", self.start)["control"]
        validate_report(ctrl, self.cfg, self.schema, 3, "start")
        self.assertFalse(ctrl["allowed"])
        self.assertTrue(ctrl["checks"][10]["blocks_start"])
        with patch.object(checks.shutil, "disk_usage", return_value=(1000*2**20,950*2**20,50*2**20)):
            result = self.call("start", dict(self.start,request_id=self.request()))
        validate_report(result["control"], self.cfg, self.schema, 3, "start")
        self.assertTrue(result["control"]["allowed"])
        self.assertEqual(result["control"]["checks"][11]["level"], "warning")
        validate_report(self.call("inspect"), self.cfg, self.schema, 3, "inspect")

    def test_inactive_return(self):
        # An isolated drill, not an implementation of backup or live restore.
        import shutil
        from hashlib import sha256
        self.simple()
        self.begin()
        self.assertEqual(self.cmd("end")["result"], "applied")
        sid, original = self.sid, self.log()
        self.assertEqual(self.call("inspect")["gate"], {"owner": "free", "activity": "idle"})
        self.s.close()
        stable = self.file.with_suffix(".snapshot")
        shutil.copyfile(self.file, stable)
        fingerprint = sha256(stable.read_bytes()).digest()
        self.open()
        self.begin()
        self.cmd("end")
        self.assertEqual(len(self.call("archive")), 2)
        self.assertEqual(self.call("inspect")["gate"]["activity"], "idle")
        self.s.close()
        changed = self.file
        self.file = changed.with_name("restored.sqlite")
        shutil.copyfile(stable, self.file)
        self.assertEqual(sha256(self.file.read_bytes()).digest(), fingerprint)
        self.open()
        self.assertEqual(self.call("inspect")["gate"]["activity"], "idle")
        self.assertEqual(self.call("history", {"session_id": sid}), original)
        self.assertEqual(self.call("history", {"session_id": self.sid})["code"], "conflict")
        self.assertEqual(len(self.call("plans")), 1)
        self.assertEqual(len(self.call("archive")), 1)
        self.assertTrue(changed.exists())
        self.assertEqual(sha256(stable.read_bytes()).digest(), fingerprint)

    def test_unchecked_rows(self):
        observed = {n: (True, "OK") for n in range(1, 14)}
        for n in range(1, 14):
            with self.subTest(row=n):
                sample = observed.copy()
                del sample[n]
                if n == 1:
                    for i in range(2, 7):
                        del sample[i]
                if n <= 2:
                    for i in (4, 5, 6, 13):
                        sample.pop(i, None)
                report = checks.report(self.s, VERSION, "start", 3, "idle", "start", sample)
                validate_report(report, self.cfg, self.schema, 3, "start")
                self.assertEqual(report["checks"][n-1]["status"], "not_checked")
                self.assertEqual(report["allowed"], n in (6, 12))

    def test_plan_pointer(self):
        self.publish()
        self.s.db.execute("UPDATE templates SET last_number=2")
        before = self.s.db.total_changes
        self.assertEqual(self.call("start", self.start)["code"], "storage")
        self.assertEqual(self.s.db.total_changes, before)
        self.assertEqual(self.call("inspect")["checks"][4]["status"], "deviation")
        self.assertFalse(self.s.safe)

    def test_report_warning(self):
        self.begin()
        self.cmd("end")
        self.s.db.execute("INSERT INTO reports VALUES (?,?,?,?,?,?,?,?)",
                          ("bad", self.sid, len(self.log()), "historical", self.now, "test", "0"*64, b"html"))
        ctrl = self.call("inspect")
        self.assertEqual(ctrl["checks"][5]["level"], "warning")
        self.assertEqual(self.s.messages["SC-06", False]["level"], "warning")
        self.assertTrue(self.call("start", dict(self.start, request_id=self.request()))["control"]["allowed"])
        self.s.db.execute("DELETE FROM reports WHERE report_id='bad'")
        self.call("inspect")
        self.assertNotIn(("SC-06", False), self.s.messages)
        self.assertEqual(self.s.messages["SC-06", True]["resolved_ms"], self.now)

    def test_pragma_and_probe(self):
        self.publish()
        self.s.db.execute("PRAGMA recursive_triggers=OFF")
        self.assertEqual(self.call("start", self.start)["code"], "storage")
        self.assertFalse(self.s.safe)
        self.open()
        with patch.object(checks, "writable", side_effect=OSError("full")):
            result = self.call("start", self.start)
        self.assertFalse(result["control"]["allowed"])
        self.assertEqual(storage.active_id(self.s.db), None)

    def test_corrupt(self):
        self.publish()
        self.s.db.execute("DROP TRIGGER immutable_event")
        self.s.db.execute("""CREATE TRIGGER immutable_event BEFORE UPDATE ON events
                          WHEN 0 BEGIN SELECT RAISE(ABORT,'immutable'); END""")
        self.open()
        ctrl = self.call("inspect")
        validate_report(ctrl, self.cfg, self.schema, 3, "inspect")
        self.assertIn("immutable_event", ctrl["checks"][1]["observed"])
        self.assertEqual(self.call("start", self.start)["code"], "unavailable")
        self.assertEqual(self.s.db.total_changes, 0)

    def test_journal_gap(self):
        self.begin()
        self.s.db.execute("DROP TRIGGER immutable_event")
        self.s.db.execute("UPDATE events SET revision=7 WHERE seq=2")
        self.s.db.execute(self.s.schema["trigger", "immutable_event"])
        self.open()
        view = self.call("subscribe")
        self.assertIsNone(view["active"])
        self.assertEqual(view["control"]["checks"][3]["status"], "deviation")
        self.assertEqual(view["control"]["gate"]["activity"], "uncertain")

    def test_missing_lager(self):
        self.file = self.file.parent / "missing.sqlite"
        self.open()
        state = self.call("subscribe")
        self.assertEqual(state["control"]["gate"]["activity"], "uncertain")
        validate_report(state["control"], self.cfg, self.schema, 3, "inspect")
        self.assertFalse(self.file.exists())

    def test_authorization(self):
        self.begin()
        msg = self.data("pause")
        before = self.log()
        self.assertEqual(self.s.call("A", "A", False, "command", msg)["code"], "forbidden")
        self.assertEqual(self.call("command", dict(msg, source="system"))["code"], "invalid")
        self.assertEqual(self.call("command", dict(msg, action="back"))["code"], "invalid")
        self.assertEqual(self.call("command", msg, "C")["code"], "version")
        self.assertFalse(self.call("hello", dict(CLIENT, panel_version="old"))["compatible"])
        self.assertEqual(self.call("plans")["code"], "version")
        self.assertEqual(self.call("history", dict(session_id=self.sid), "B"), before)
        self.assertEqual(self.call("receipt", dict(request_id=self.start["request_id"]), "B")["code"],
                         "conflict")

    def test_connection_and_draft(self):
        self.publish()
        self.call("draft", dict(template_id=self.tid, base_revision=1, dirty=True))
        self.s.disconnect("A")
        result = self.call("start", self.start, "B", connected=iter([True, False]).__next__)
        self.assertEqual(result["code"], "unavailable")
        self.assertIsNone(storage.active_id(self.s.db))
        self.assertEqual(self.call("start", self.start, "B")["receipt"]["result"], "applied")

    def test_lost_commit(self):
        self.simple()
        self.publish()
        old = self.s.commit
        def lost():
            old()
            raise sqlite3.OperationalError("lost response")
        with patch.object(self.s, "commit", side_effect=lost):
            self.assertEqual(self.call("start", self.start)["code"], "storage")
        self.assertFalse(self.s.safe)
        self.open()
        again = self.call("start", self.start)
        self.assertTrue(again["receipt"]["replayed"])
        self.assertIsNone(again["control"])
        self.assertEqual(self.s.db.execute("SELECT count(*) FROM sessions").fetchone()[0], 1)
        self.assertEqual(self.call("receipt", dict(request_id=self.start["request_id"])), again["receipt"])

    def test_failed_transactions(self):
        self.simple()
        self.begin()
        n = self.msg()
        for action, point in (("note", 1), ("end", None)):
            data = self.data(action, point)
            with patch.object(self.s, "commit", side_effect=sqlite3.OperationalError("disk full")):
                self.assertEqual(self.call("command", data)["code"], "storage")
            self.open()
            self.assertEqual(self.msg(), n)
            self.assertEqual(self.s.db.execute("SELECT count(*) FROM final_jobs").fetchone()[0], 0)
            self.assertIsNone(self.view()["last_note"])
            self.assertEqual(self.view()["status"], "running")

    def test_transaction_boundaries(self):
        self.simple()
        attempt = dict(operation="import", request_id=self.request(), name="IPL", template_id=None,
                       base_revision=None, candidate=self.plan)
        for op in ("publish", "start", "note", "end"):
            if op == "start":
                attempt = dict(template_id=self.tid, template_revision=1, request_id=self.request(),
                               draft_choice="clean")
            elif op in ("note", "end"):
                attempt = self.data(op, 1 if op == "note" else None)
            route = op if op in ("publish", "start") else "command"
            count = self.msg()
            with patch.object(self.s, "commit", side_effect=sqlite3.OperationalError("before")):
                self.assertEqual(self.call(route, attempt)["code"], "storage")
            self.open()
            self.assertEqual(self.msg(), count)
            if route == "command":
                attempt["revision"] = self.s.current.revision
            old = self.s.commit
            def after():
                old()
                raise sqlite3.OperationalError("after")
            with patch.object(self.s, "commit", side_effect=after):
                self.assertEqual(self.call(route, attempt)["code"], "storage")
            self.open()
            result = self.call(route, attempt)
            receipt = result.get("receipt", result)
            self.assertTrue(receipt["replayed"])
            self.assertEqual(self.msg(), count+1)
            if op == "publish":
                self.tid = receipt["resource_id"]
            elif op == "start":
                self.sid = receipt["resource_id"]
        self.assertEqual([e["kind"] for e in self.log()].count("noted"), 1)
        self.assertEqual(self.log()[-1]["kind"], "aborted")
        self.assertEqual(self.s.db.execute("SELECT count(*) FROM final_jobs").fetchone()[0], 1)


class Transport(unittest.IsolatedAsyncioTestCase):
    async def test_competing_clients(self):
        with TemporaryDirectory() as tmp:
            w = Worker()
            await w.open(Path(tmp) / "trial.sqlite", create=True)
            try:
                def ask(user, op, data=None, send=None):
                    return w.request(user, user, lambda: True, op, data, send)
                views = {"A": [], "B": []}
                for user, log in views.items():
                    await ask(user, "hello", CLIENT)
                    await ask(user, "subscribe", send=log.append)
                preview = await ask("A", "import", IPL)
                plan = await ask("A", "publish", dict(operation="import", request_id="p", name="IPL",
                                template_id=None, base_revision=None, candidate=preview["candidate"]))
                def start(user):
                    return ask(user, "start", dict(template_id=plan["resource_id"], template_revision=1,
                               request_id="start_"+user, draft_choice="clean"))
                both = await asyncio.gather(start("A"), start("B"))
                self.assertEqual(sum("receipt" in item for item in both), 1)
                self.assertEqual(views["A"][-1]["active"]["session_id"], views["B"][-1]["active"]["session_id"])
                for log in views.values():
                    self.assertEqual([v["stream_seq"] for v in log], list(range(1, len(log)+1)))
                await w.disconnect("B")
                self.assertEqual((await ask("B", "plans"))["code"], "version")
            finally:
                await w.shutdown()
            self.assertFalse(w.clients)
            self.assertIsNone(w.service.db)


if __name__ == "__main__":
    unittest.main()
