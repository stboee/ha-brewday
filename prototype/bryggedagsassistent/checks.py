"""Read-only inspection and an operation-bound start check, using the D17 catalogue."""
from contextlib import closing
from hashlib import sha256
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path

from . import storage
from .contracts import VERSION, Fault


def pragmas(db):
    return tuple(db.execute("PRAGMA " + name).fetchone()[0]
                 for name in ("foreign_keys", "recursive_triggers", "journal_mode", "synchronous"))


def writable(parent):
    with TemporaryDirectory(dir=parent) as folder:
        path = Path(folder) / "probe.sqlite"
        with closing(sqlite3.connect(path)) as test:
            test.execute("CREATE TABLE probe(value INTEGER)")
            test.execute("INSERT INTO probe VALUES(42)")
            test.commit()
        with closing(sqlite3.connect(path)) as test:
            ok = test.execute("SELECT value FROM probe").fetchone() == (42,)
    return ok and not path.exists()


def check(service, panel, start=None):
    db, c = service.db, service.contracts
    scope = "start" if start else "inspect"
    data_version, activity = None, "uncertain"
    observations = {}

    def observe(idx, ok, text):
        observations[idx] = bool(ok), str(text)

    try:
        if db is not None and service.path.is_file() and service.file_id() == service.identity:
            data_version = db.execute("PRAGMA user_version").fetchone()[0]
            observe(1, True, "Kjent lager åpnet.")
        else:
            observe(1, False, "Lager utilgjengelig eller byttet.")
        if data_version is not None:
            actual = storage.ensure_schema(db)
            changed = sorted(k for k in service.schema.keys() | actual.keys()
                             if service.schema.get(k) != actual.get(k))
            info = f"Versjon {data_version}" + (", avvik: " + ":".join(changed[0])[:120] if changed else "")
            observe(2, not changed and data_version == 3, info)
        if observations.get(2, (False,))[0]:
            ok = (db.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and
                  db.execute("PRAGMA foreign_key_check").fetchone() is None)
            observe(3, ok, "Integritet og nøkler OK." if ok else "Feil i integritet eller referanser.")
            if ok:
                for sid, in db.execute("SELECT session_id FROM sessions"):
                    storage.replay(db, c, sid)
                activity = "active" if storage.active_id(db) else "idle"
                observe(4, True, "Gyldig journal, " + activity)
                for rid, in db.execute("SELECT rev_key FROM template_revisions"):
                    storage.load(db, c, rid)
                media = db.execute("SELECT count(*) FROM media_assets").fetchone()[0]
                bad = db.execute("""SELECT count(*) FROM templates t WHERE last_number !=
                    coalesce((SELECT max(revision) FROM template_revisions r
                              WHERE r.template_id=t.template_id),-1)""").fetchone()[0]
                observe(5, not media and not bad, f"{media} medieobjekter, {bad} ugyldige planpekere.")
                errors = sum(sha256(html).hexdigest() != digest
                             for html, digest in db.execute("SELECT html,digest FROM reports"))
                observe(6, not errors, f"{errors} rapporter med feil sum.")
    except (sqlite3.Error, OSError, Fault, ValueError, KeyError):
        missing = next((i for i in range(1, 7) if i not in observations), 6)
        observe(missing, False, "Lager eller innhold kunne ikke bekreftes.")
    owner = service.owner
    observe(7, activity == "idle" and owner == ("start" if start else "free"),
            f"Aktivitet: {activity}, reservasjon: {owner}")
    if panel is not None:
        observe(8, panel == VERSION, "Administrator, panel " + panel)
    if start:
        try:
            if db is not None:
                settings = pragmas(db)
                observe(9, settings == (1, 1, "delete", 3), settings)
            ok = writable(service.path.parent)
            observe(10, ok, "Skriveprøve OK." if ok else "Skriveprøve feilet.")
        except (sqlite3.Error, OSError):
            observe(10, False, "Kan ikke skrive, lese eller rydde prøveområdet.")
        try:
            total, used, free = shutil.disk_usage(service.path.parent)
            text = f"{free // 2**20} MiB ledig, {100*used/total:.2f} % brukt"
            observe(11, free >= 50 * 2**20 and used * 100 < total * 99, text)
            observe(12, free >= 250 * 2**20 and used * 100 < total * 95, text)
        except (OSError, ZeroDivisionError):
            pass
        if observations.get(5, (False,))[0]:
            try:
                tid = start["template_id"]
                storage.selected(db, tid, start["template_revision"], latest=True)
                clear = not any(tid in drafts for drafts in service.drafts.values())
                observe(13, clear, "Valgt revisjon OK." if clear else "Uavklart kladd i åpent panel.")
            except (sqlite3.Error, Fault):
                observe(13, False, "Revisjonen er utdatert eller utilgjengelig.")
    if owner in ("start", "backup", "restore") and activity != "idle":
        # No valid reservation can be advertised without evidence of inactivity.
        owner = "free"
    return report(service, panel, scope, data_version, activity, owner, observations)


def report(service, panel, scope, data_version, activity, owner, observations):
    c, start = service.contracts, scope == "start"
    rows = []
    for key, source, group, policy, _, method, target, remedy in c.rules:
        if group == "start" and not start:
            continue
        ok, observed = observations.get(int(key[-2:]), (False, None))
        blocked = not ok and policy == "block"
        warning = (key == "SC-07" and observed is not None and activity == "active") or not blocked
        status = "ok" if ok else ("not_checked" if observed is None else "deviation")
        rows.append(dict(check_id=key, source=source, method=method, target=target,
                         status=status, observed=observed, blocks_start=blocked,
                         level="ok" if ok else ("warning" if warning else "error"),
                         conclusion="OK" if ok else ("Ikke kontrollert" if observed is None else "Avvik"),
                         remedy=None if ok else remedy))
    require_ids = [f"SC-{i:02}" for i in range(1, 14 if start else 9)]
    if [r["check_id"] for r in rows] != require_ids:
        raise Fault("storage", "Ufullstendig kontrollkatalog.")
    allowed = start and not any(r["blocks_start"] for r in rows)
    return c.validate("Kontroll", dict(scope=scope, checked_ms=service.clock(), allowed=allowed,
                      checks=rows, integration_version=VERSION, panel_version=panel,
                      data_version=data_version, last_command=service.last_command,
                      restore_result=service.restore_result, gate=dict(activity=activity, owner=owner)))
