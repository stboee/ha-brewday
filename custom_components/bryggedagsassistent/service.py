"""All entry points run serially on one worker. HA handles the authenticated identity."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import sqlite3
import time

from .contracts import Contracts, Fault, VERSION, encode, require
from . import checks, plans, storage
from .engine import Run

WRITE = ("publish", "start", "command")


def utc_ms():
    return time.time_ns() // 1_000_000


def mono_ms():
    return time.monotonic_ns() // 1_000_000


def answer(data, result, resource=None, revision=None, error=None):
    return dict(request_id=data["request_id"], result=result, resource_id=resource,
                revision=revision, error=error, replayed=False)


class Service:
    def __init__(self, path, *, create=False, clock=utc_ms, monotonic=mono_ms, boot=None,
                 timezone="Europe/Oslo"):
        self.contracts = Contracts()
        self.path, self.clock, self.monotonic = Path(path), clock, monotonic
        self.zone = timezone
        self.schema = storage.reference(self.contracts.ddl)
        self.owner, self.last_command, self.restore_result = "free", None, "none"
        self.clients, self.drafts, self.streams, self.buttons = {}, {}, {}, {}
        self.db = self.current = self.identity = None
        self.messages = {}
        self.generation = 0
        self.failed = False
        self.boot = boot or storage.key()
        self._open(create)

    def file_id(self):
        stat = self.path.stat()
        return stat.st_dev, stat.st_ino

    def _open(self, create):
        try:
            self.db = storage.open_db(self.path, self.contracts.ddl, create)
            self.identity = self.file_id()
        except (sqlite3.Error, OSError) as exc:
            if create:
                raise Fault("storage", "Kunne ikke opprette et nytt separat lager.") from exc
        self.inspect(None)
        if not self.safe:
            # A later inspection must never unlock writes without reconstruction.
            self.failed = True
            self.restore_result = "failed"
        if self.safe:
            try:
                sid = storage.active_id(self.db)
                if sid:
                    with self.transaction():
                        run = storage.replay(self.db, self.contracts, sid)
                        before = len(run.events)
                        run.restore(self.clock(), self.boot, VERSION)
                        storage.append(self.db, self.contracts, run, before)
                    self.current = run
                    self.restore_result = "restored"
                    self.generation += 1
                self.inspect(None)
            except (Fault, sqlite3.Error, OSError):
                self.restore_result = "failed"
                self.block("Gjenoppretting mislyktes. Kontroller lageret.")

    @property
    def safe(self):
        return not self.failed and all(not row["blocks_start"] for row in self.control["checks"][:6])

    def close(self):
        self.clients.clear()
        self.streams.clear()
        self.drafts.clear()
        if self.db is not None:
            self.db.close()
            self.db = None

    def disconnect(self, client):
        for store in (self.clients, self.drafts, self.streams):
            store.pop(client, None)

    def message(self, source, problem, level="error"):
        active = self.messages.get((source, False))
        if problem and (not active or active["message"] != problem):
            self.messages[source, False] = dict(source=source, message_id=storage.key(), at_ms=self.clock(),
                                                level=level, message=problem, resolved_ms=None)
        elif not problem and active:
            self.messages[source, True] = dict(self.messages.pop((source, False)), resolved_ms=self.clock())

    def block(self, message):
        self.failed = True
        self.message("Lager", message)
        self.generation += 1
        self.inspect(None)

    def inspect(self, panel):
        self.control = checks.check(self, panel)
        for row in self.control["checks"][:6]:
            if row["status"] != "not_checked":
                self.message(row["check_id"], None if row["status"] == "ok" else row["observed"], row["level"])
        if self.failed:
            self.control["gate"] = dict(activity="uncertain", owner="free")
            for idx in (3, 6):
                if self.control["checks"][idx]["status"] == "deviation" and idx == 3:
                    continue
                row = self.control["checks"][idx]
                row.update(level="error", observed=None, status="not_checked", blocks_start=True,
                           conclusion="Avstemming kreves.", remedy="Gjenåpne kjent lager og sjekk journalen.")
        return self.control

    def snapshot(self, client):
        require(client in self.clients, "Koble til på nytt.", code="version")
        if self.control["panel_version"] is None:
            self.inspect(VERSION)
        control = self.control
        active, last = None, None
        if self.safe:
            if self.current:
                active = self.current.projection(self.clock())
            else:
                row = self.db.execute("""SELECT session_id FROM events WHERE kind IN ('finished','aborted')
                                      ORDER BY at_ms DESC,rowid DESC LIMIT 1""").fetchone()
                if row:
                    last = storage.close_status(self.db, self.contracts, row[0])
        if not self.safe and control["gate"]["activity"] == "active":
            control = dict(control, gate=dict(activity="uncertain", owner="free"))
        seq = self.streams.get(client, 0) + 1
        result = self.contracts.validate("Oppdatering", dict(stream_seq=seq, active=active, last_close=last,
                                          control=control, messages=list(self.messages.values())))
        self.streams[client] = seq
        return result

    @contextmanager
    def transaction(self):
        require(self.safe and checks.pragmas(self.db) == (1, 1, "delete", 3),
                "Utrygg skriveforbindelse.", code="storage")
        require(self.file_id() == self.identity, "Byttet lager.", code="storage")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.commit()
        except BaseException:
            self.db.rollback()
            raise

    def commit(self):
        self.db.commit()

    def call(self, client, actor, admin, op, payload=None, connected=lambda: True):
        try:
            require(actor and admin is True, "Krever administrator.", code="forbidden")
            c = self.contracts
            require(op in c.routes, "Ukjent operasjon.")
            incoming, outgoing = c.routes[op]
            if op == "hello":
                self.disconnect(client)
                c.validate(incoming, payload)
                ok = payload == {"api": c.spec["api"], "panel_version": VERSION}
                if ok:
                    self.clients[client] = actor
                result = dict(api=c.spec["api"], integration_version=VERSION, compatible=ok)
            else:
                require(self.clients.get(client) == actor and connected(),
                        "Oppdater panelet og koble til igjen.", code="version")
                if op == "import":
                    return plans.parse_v1(c, payload)
                c.validate(incoming, payload)
                result = self.dispatch(client, actor, op, payload, connected)
            return c.validate(outgoing, result)
        except Fault as exc:
            if exc.error["code"] in ("storage", "corrupt"):
                self.block("Lagerkontroll feilet. Kontroller og åpne på nytt.")
            return exc.error
        except (UnicodeError, RecursionError):
            return Fault("invalid", "Ugyldig tekst eller struktur.").error
        except (sqlite3.Error, OSError):
            self.block("Lagring er uavklart. Kontroller tilgangen og gjenåpne lageret.")
            return Fault("storage", "Avstem forespørselen før nytt trykk.").error

    def dispatch(self, client, actor, op, data, connected):
        db, c = self.db, self.contracts
        if op == "inspect":
            return self.inspect(VERSION)
        if op == "subscribe":
            self.streams[client] = 0
            return self.snapshot(client)
        require(self.safe, "Lageret er ikke avklart. Se systemkontroll.", code="unavailable")
        if op == "receipt":
            return storage.receipt(db, actor, data["request_id"])
        if op == "plans":
            return storage.plans(db)
        if op == "plan":
            return storage.load(db, c, storage.selected(db, data["template_id"], data["revision"]))
        if op == "draft":
            tid = data["template_id"]
            markers = self.drafts.setdefault(client, {})
            if data["dirty"]:
                require(not self.current, "Kan ikke redigere under brygging.", code="conflict")
                storage.selected(db, tid, data["base_revision"], latest=True)
                markers[tid] = data["base_revision"]
            else:
                require(markers.get(tid, data["base_revision"]) == data["base_revision"],
                        "Feil kladdrevisjon.", code="conflict")
                markers.pop(tid, None)
            return data
        if op == "archive":
            rows = []
            for sid, in db.execute("SELECT session_id FROM sessions ORDER BY rowid DESC"):
                run = storage.replay(db, c, sid)
                rows.append(dict(session_id=sid, category=run.terminal or "active", reports=[],
                                 size_bytes=len(encode(run.events))))
            return rows
        if op == "history":
            return storage.replay(db, c, data["session_id"]).events
        if op == "close_status":
            return storage.close_status(db, c, data["session_id"])
        require(op in WRITE, "Ukjent operasjon.")
        if op == "command":
            require(data["action"] in c.spec["actions"] and not data["photos"], "Ikke støttet i P1.")
        if op == "publish":
            require(data["operation"] in ("import", "save"), "Ikke støttet i P1.")
        digest = sha256(encode([op, data])).hexdigest()
        saved = storage.receipt(db, actor, data["request_id"], digest)
        if saved:
            return dict(receipt=saved, control=None) if op == "start" else saved
        require(self.owner == "free", "Annen operasjon har enerett.", code="conflict")
        if op == "start":
            require(not self.current, "Brygging pågår.", code="conflict")
            self.owner = "start"
        try:
            return self.write(client, actor, op, data, digest, connected)
        finally:
            self.owner = "free"

    def write(self, client, actor, op, data, digest, connected):
        db, c, control = self.db, self.contracts, None
        now = self.clock()
        run = self.current
        with self.transaction():
            if op == "start":
                control = checks.check(self, VERSION, data)
                if any(row["blocks_start"] for row in control["checks"][:6]):
                    # Never record even a rejection in an untrusted store.
                    raise Fault("storage", "Lageret må kontrolleres på nytt før start.")
                if not control["allowed"]:
                    error = Fault("conflict", "Start sperret. Se systemkontrollen.").error
                    response = answer(data, "rejected", error=error)
                else:
                    rid = storage.selected(db, data["template_id"], data["template_revision"], latest=True)
                    plan = storage.load(db, c, rid)["plan"]
                    sid = storage.key()
                    db.execute("INSERT INTO sessions VALUES (?,?,?,?)", (sid, rid, self.zone, VERSION))
                    run = Run(sid, plan, [])
                    run.start(self.clock(), data, self.zone, VERSION)
                    storage.append(db, c, run, 0)
                    response = answer(data, "applied", sid, 1)
            elif op == "publish":
                require(not storage.active_id(db), "Brygging pågår.", code="conflict")
                plans.validate(c, data["candidate"])
                tid, revision = storage.publish(db, data, now)
                response = answer(data, "applied", tid, revision)
            else:
                sid = data["session_id"]
                require(run and sid == run.sid == storage.active_id(db),
                        "Feil eller lukket sesjon.", code="conflict")
                run = storage.replay(db, c, sid)
                before = len(run.events)
                button = sid, data["action"]
                press = self.monotonic()
                ignored = press - self.buttons.get(button, press - 2000) < 2000
                if not ignored:
                    self.buttons[button] = press
                result, error = run.act(now, data, ignored)
                storage.append(db, c, run, before)
                response = answer(data, result, sid, run.revision, error)
            c.validate("Svar", response)
            storage.record(db, actor, digest, response)
            require(connected(), "Forbindelsen ble avbrutt.", code="unavailable")
        self.current = None if run and run.terminal else run
        if response["result"] == "applied":
            self.last_command = data.get("action", op)
            if op == "publish":
                self.drafts.get(client, {}).pop(data["template_id"], None)
            elif op == "start":
                self.buttons.clear()
        self.owner = "free"
        self.generation += 1
        if op != "command" or not self.current:
            self.inspect(VERSION)
        else:
            self.control = dict(self.control, last_command=self.last_command)
        return dict(receipt=response, control=control) if op == "start" else response

    def tick(self):
        """One scheduler for this integration. No database write or full replay on idle ticks."""
        run = self.current
        if not self.safe or not run or run.paused is not None or self.owner != "free":
            return
        now = self.clock()
        if not any(not i["requires_confirmation"] and run.due(i, now) <= now for i in run.remaining()):
            return
        try:
            with self.transaction():
                fresh = storage.replay(self.db, self.contracts, run.sid)
                before = len(fresh.events)
                fresh.begin(now)
                fresh.advance()
                storage.append(self.db, self.contracts, fresh, before)
            self.current = fresh
            self.generation += 1
        except (sqlite3.Error, OSError, Fault):
            self.block("Automatisk registrering mislyktes. Kontroller lageret.")
