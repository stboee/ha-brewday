"""SQL mapping for v3. Owned by a single worker, no separate state file."""
from contextlib import closing
import sqlite3
from uuid import uuid4

from .contracts import require
from .engine import Run, invariant
from .plans import validate


def key():
    return uuid4().hex


def ensure_schema(db):
    return {(kind, name): sql for kind, name, sql in db.execute(
        "SELECT type,name,sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*' AND sql IS NOT NULL")}


def reference(ddl):
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(ddl)
        return ensure_schema(db)


def open_db(path, ddl, create):
    if create:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.touch(mode=0o600, exist_ok=False)
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True, isolation_level=None, timeout=2)
    try:
        db.row_factory = sqlite3.Row
        if create:
            db.executescript(ddl)
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA recursive_triggers=ON")
        db.execute("PRAGMA synchronous=EXTRA")
        db.execute("PRAGMA trusted_schema=OFF")
        return db
    except BaseException:
        db.close()
        raise


def publish(db, data, now):
    plan = data["candidate"]
    if data["operation"] == "import":
        tid, revision, name = key(), 1, data["name"]
        db.execute("INSERT INTO templates VALUES (?,1,0)", (tid,))
    else:
        tid = data["template_id"]
        row = db.execute("""SELECT name,revision FROM templates JOIN template_revisions USING(template_id)
                            WHERE template_id=? AND visible AND last_number=revision""", (tid,)).fetchone()
        require(row and row["revision"] == data["base_revision"], "Planen er endret.", code="conflict")
        revision, name = row["revision"] + 1, data["name"] or row["name"]
    rid = key()
    for p in plan["phases"]:
        db.execute("INSERT INTO phases VALUES (?,?,?,?,?,?)",
                   (rid, p["id"], p["order_id"], p["enabled"], p["title"], p["duration_min"]))
        for item in p["items"]:
            db.execute("""INSERT INTO phase_points VALUES
                       (:rid,:pid,:id,:enabled,:priority,:type,:name,:description,:expected_value,
                        :reference,:offset_min,:requires_confirmation)""", dict(item, rid=rid, pid=p["id"]))
    for t in plan["timers"]:
        db.execute("INSERT INTO timers VALUES (:rid,:id,:order_id,:enabled,:text,:mode,:pause_behavior)",
                   dict(t, rid=rid))
        for side in ("start", "end"):
            db.execute("INSERT INTO timer_anchors VALUES (:rid,:tid,:side,:event,:phase_id,:point_id,:offset_min)",
                       dict(t[side], rid=rid, tid=t["id"], side=side))
    # The parent seals the immutable revision only after its children exist.
    db.execute("INSERT INTO template_revisions VALUES (?,?,?,?,?,?,?)",
               (rid, tid, revision, now, name, plan["note"], plan["schema_version"]))
    return tid, revision


def plans(db):
    return [dict(r) for r in db.execute("""SELECT template_id,revision,name FROM templates
            JOIN template_revisions USING(template_id) WHERE visible AND revision=last_number
            ORDER BY name,template_id""")]


def load(db, contracts, rid):
    meta = db.execute("SELECT * FROM template_revisions WHERE rev_key=?", (rid,)).fetchone()
    invariant(meta is not None)
    plan = dict(schema_version=meta["schema_version"], note=meta["note"], phases=[], timers=[], attachments=[])
    for row in db.execute("SELECT * FROM phases WHERE rev_key=? ORDER BY order_id", (rid,)):
        p = dict(id=row["phase_id"], order_id=row["order_id"], enabled=bool(row["enabled"]),
                 title=row["title"], duration_min=row["duration_min"], items=[], attachments=[])
        for item in db.execute("""SELECT point_id AS id, enabled, priority, type, name, description,
                                expected_value, reference, offset_min, requires_confirmation
                                FROM phase_points WHERE rev_key=? AND phase_id=? ORDER BY priority,point_id""",
                               (rid, p["id"])):
            obj = dict(item)
            obj.update(enabled=bool(obj["enabled"]), requires_confirmation=bool(obj["requires_confirmation"]),
                       attachments=[])
            p["items"].append(obj)
        plan["phases"].append(p)
    for row in db.execute("""SELECT timer_id AS id,order_id,enabled,text,mode,pause_behavior
                            FROM timers WHERE rev_key=? ORDER BY order_id""", (rid,)):
        timer = dict(row)
        timer["enabled"] = bool(timer["enabled"])
        for anchor in db.execute("""SELECT side,event,phase_id,point_id,offset_min FROM timer_anchors
                                 WHERE rev_key=? AND timer_id=?""", (rid, timer["id"])):
            item = dict(anchor)
            side = item.pop("side")
            timer[side] = item
        plan["timers"].append(timer)
    validate(contracts, plan)
    return dict(template_id=meta["template_id"], revision=meta["revision"], name=meta["name"],
                saved_ms=meta["saved_ms"], plan=plan)


def selected(db, tid, revision, latest=False):
    row = db.execute("""SELECT rev_key,last_number FROM template_revisions JOIN templates USING(template_id)
                      WHERE template_id=? AND revision=? AND visible""", (tid, revision)).fetchone()
    require(row and (not latest or row["last_number"] == revision),
            "Velg en synlig og oppdatert revisjon.", code="conflict")
    return row["rev_key"]


def append(db, contracts, run, before):
    for event in run.events[before:]:
        contracts.validate("Hendelse", event)
        pair = run.sid, event["seq"]
        body = event["payload"]
        if event["kind"] == "noted":
            db.execute("INSERT INTO point_notes VALUES (?,?,?)", (*pair, body["note"]))
        elif event["kind"] == "state_restored":
            r = body["restored"]
            db.execute("INSERT INTO restorations VALUES (?,?,?,?,?,?,?,?)",
                       (*pair, r["boot_id"], r["source"], r["status"], r["elapsed_ms"],
                        r["relation"], body["version"]))
        elif event["kind"] == "operator_action":
            db.execute("INSERT INTO operator_actions VALUES (?,?,?,?)",
                       (*pair, body["command"], body["outcome"]))
        db.execute("""INSERT INTO events VALUES (:session_id,:seq,:revision,:kind,:at_ms,:source,:request_id,
                   :phase_id,:attempt,:point_id,:due_ms,:reason,:delayed)""",
                   dict(event, reason=body["reason"], delayed=body["delayed"]))
    if run.terminal and before < len(run.events):
        db.execute("INSERT INTO final_jobs(session_id,through_seq,state) VALUES (?,?,'pending')",
                   (run.sid, len(run.events)))


def active_id(db):
    rows = db.execute("SELECT session_id FROM open_sessions LIMIT 2").fetchall()
    invariant(len(rows) <= 1)
    return rows[0][0] if rows else None


def replay(db, contracts, sid):
    meta = db.execute("SELECT * FROM sessions WHERE session_id=?", (sid,)).fetchone()
    require(meta, "Ingen slik sesjon.", code="conflict")
    plan = load(db, contracts, meta["rev_key"])
    phases = {p["id"]: p for p in plan["plan"]["phases"]}
    events = []
    for row in db.execute("""SELECT e.*,n.note,a.outcome,a.command,r.boot_id,r.source AS origin,
                r.status,r.elapsed_ms,r.relation,r.version FROM events e
                LEFT JOIN point_notes n USING(session_id,seq)
                LEFT JOIN operator_actions a USING(session_id,seq)
                LEFT JOIN restorations r USING(session_id,seq)
                WHERE session_id=? ORDER BY seq""", (sid,)):
        e = dict(row)
        data = {k: e.pop(k) for k in ("note", "reason", "command", "outcome", "version", "delayed")}
        if data["delayed"] is not None:
            data["delayed"] = bool(data["delayed"])
        data.update(photos=[], template_id=None, template_revision=None, timezone=None, restored=None)
        boot, origin, status, elapsed, relation = (e.pop(k) for k in
                                                 ("boot_id", "origin", "status", "elapsed_ms", "relation"))
        if e["kind"] == "started":
            data.update(template_id=plan["template_id"], template_revision=plan["revision"],
                        timezone=meta["timezone"], version=meta["version"])
        elif e["kind"] == "state_restored":
            invariant(e["phase_id"] in phases)
            data["restored"] = dict(boot_id=boot, source=origin, status=status, elapsed_ms=elapsed,
                                    phase_duration_ms=phases[e["phase_id"]]["duration_min"] * 60000,
                                    relation=relation, delta_ms=None if e["due_ms"] is None
                                    else e["at_ms"] - e["due_ms"])
        e.update(schema_version="2.1", payload=data)
        events.append(contracts.validate("Hendelse", e))
    invariant(events)
    run = Run(sid, plan["plan"], events)
    job = db.execute("SELECT through_seq FROM final_jobs WHERE session_id=?", (sid,)).fetchone()
    invariant((job and job[0] == len(events)) if run.terminal else job is None)
    return run


def receipt(db, actor, request_id, digest=None):
    row = db.execute("SELECT * FROM command_receipts WHERE request_id=?", (request_id,)).fetchone()
    if not row and digest:
        return None
    require(row and row["actor_key"] == actor and (not digest or row["request_hash"] == digest),
            "Kan ikke bekrefte forespørselen.", code="conflict")
    error = None
    if row["error_code"]:
        error = {k: row["error_" + k] for k in ("code", "message", "path", "sheet", "row", "column")}
    return dict(request_id=request_id, resource_id=row["resource_id"], revision=row["revision"],
                result=row["result"], error=error, replayed=True)


def record(db, actor, digest, response):
    r, err = response, response["error"] or {}
    db.execute("INSERT INTO command_receipts VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
               (r["request_id"], actor, digest, r["result"], r["resource_id"], r["revision"],
                *(err.get(k) for k in ("code", "message", "path", "sheet", "row", "column"))))


def close_status(db, contracts, sid):
    run = replay(db, contracts, sid)
    require(run.terminal, "Sesjonen er ikke avsluttet.", code="conflict")
    state = db.execute("SELECT state FROM final_jobs WHERE session_id=?", (sid,)).fetchone()[0]
    require(state == "pending", "Denne rapportutgaven støttes ikke i P1.", code="version")
    return dict(session_id=sid, revision=run.revision, status=run.terminal, report_state=state,
                report=None, error=None)
