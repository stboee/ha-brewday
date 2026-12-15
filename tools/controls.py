"""Design checks only. Never open an operator's database or grant runtime permission."""
from contextlib import closing
from hashlib import sha256
import re
import sqlite3

from jsonschema import Draft202012Validator
import yaml


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


CLASSES = {"pending": "Ikke ennå", "irrelevant": "Ikke aktuelt", "optional": "Valgfritt",
           "unknown": "Ukjent", "alternative": "Annen variant", "initial": "Første revisjon"}


def read_controls(spec):
    return yaml.safe_load((spec / "controls.yaml").read_text(encoding="utf8"))


def snapshot(db):
    """Exact CREATE definitions, including predicates and literal values. Ignore SQLite auto-objects."""
    objects = {"user_version": str(db.execute("PRAGMA user_version").fetchone()[0])}
    for typ, name, sql in db.execute(
            "SELECT type,name,sql FROM main.sqlite_schema WHERE sql IS NOT NULL "
            "AND name NOT GLOB 'sqlite_*' ORDER BY type,name"):
        objects[typ + ":" + name] = sha256(sql.encode("utf8")).hexdigest()
    return objects


def compare_schema(expected, db):
    actual = snapshot(db)
    return sorted(key for key in expected.keys() | actual.keys() if expected.get(key) != actual.get(key))


def check_config(cfg, req):
    rules = {r["id"] for r in req["krav"]}
    ensure(cfg["version"] == req["versjon"], "Kontrollversjon")
    seen = set()
    for key, source, scope, policy, ids, method, target, remedy in cfg["checks"]:
        ensure(re.fullmatch("SC-[0-9]{2}", key) and key not in seen, key)
        ensure(scope in ("both", "start") and policy in ("block", "warn"), key)
        ensure(scope == ("both" if key <= "SC-08" else "start"), "Kontrollsett: " + key)
        ensure(policy == ("warn" if key in ("SC-06", "SC-12") else "block"), "Startvern: " + key)
        ensure(all(t.strip() for t in (source, ids, method, target, remedy)) and set(ids.split()) <= rules, key)
        seen.add(key)
    ensure(seen == {f"SC-{x:02}" for x in range(1, 14)}, "Ufullstendig kontrollsett")
    return rules


def validate_report(report, cfg, schema, version, expected_scope):
    """Independent acceptance oracle for synthetic messages. Does not perform probes."""
    Draft202012Validator({"$defs": schema["$defs"], "$ref": "#/$defs/Kontroll"}).validate(report)
    ensure(report["scope"] == expected_scope, "Feil kontrollsett")
    checks = {c[0]: c for c in cfg["checks"] if c[2] == "both" or expected_scope == "start"}
    rows = {r["check_id"]: r for r in report["checks"]}
    ensure(len(rows) == len(report["checks"]) and rows.keys() == checks.keys(), "Ufullstendig kontroll")
    for key, (_, source, _, policy, _, method, target, _) in checks.items():
        row = rows[key]
        ensure((row["source"], row["method"], row["target"]) == (source, method, target), key)
        blocked = policy == "block" and row["status"] != "ok"
        level = "ok" if row["status"] == "ok" else ("error" if blocked else "warning")
        if key == "SC-07" and row["status"] == "deviation" and report["gate"]["activity"] == "active":
            level = "warning"  # Normal aktivitet sperrer ny start uten å bety korrupsjon.
        ensure(row["level"] == level and row["blocks_start"] == blocked, key)
    if report["data_version"] is None:
        ensure(rows["SC-01"]["status"] != "ok", "SC-01")
    if report["data_version"] != version:
        ensure(rows["SC-02"]["status"] != "ok", "SC-02")
    if report["panel_version"] is None:
        ensure(rows["SC-08"]["status"] == "not_checked", "SC-08")
    if report["panel_version"] != report["integration_version"]:
        ensure(rows["SC-08"]["status"] != "ok", "SC-08")
    gate = report["gate"]
    if gate["activity"] != "idle" or gate["owner"] != ("start" if expected_scope == "start" else "free"):
        ensure(rows["SC-07"]["status"] != "ok", "SC-07")
    if rows["SC-01"]["status"] != "ok":
        ensure(all(rows[k]["status"] == "not_checked"
                   for k in ("SC-02", "SC-03", "SC-04", "SC-05", "SC-06")), "SC-01")
    if rows["SC-02"]["status"] != "ok":
        ensure(all(rows[k]["status"] == "not_checked"
                   for k in ("SC-04", "SC-05", "SC-06")), "SC-02")
        if expected_scope == "start":
            ensure(rows["SC-13"]["status"] == "not_checked", "SC-13")
    allowed = expected_scope == "start" and not any(row["blocks_start"] for row in rows.values())
    ensure(report["allowed"] == allowed, "Feil startbeslutning")


def validate_restore(event, schema):
    Draft202012Validator({"$defs": schema["$defs"], "$ref": "#/$defs/Hendelse"}).validate(event)
    ensure(event["kind"] == "state_restored", "Ikke gjenoppretting")
    due = event["due_ms"]
    expected = None if due is None else event["at_ms"] - due
    ensure(event["payload"]["restored"]["delta_ms"] == expected, "Gjenoppretting.delta_ms")


def nullable(prop):
    return any(v.get("type") == "null" for v in prop.get("anyOf", [prop]))


def inventory(db, cols, cfg, req, schema):
    rules = check_config(cfg, req)
    models = schema["$defs"]
    roles = [role.strip().casefold() for group, names in cfg["roles"] for role in names.split(",")]
    ensure("" not in roles and len(set(roles)) == len(roles), "Rollenavn")
    used = set()

    def check_roles(names, key):
        parts = {r.strip().casefold() for r in names.split(",")}
        ensure(parts <= set(roles), "Ukjent rolle: " + key + " " + names)
        used.update(parts)

    for name, (_, producer, consumers, *_) in cols.items():
        check_roles(producer, name)
        check_roles(consumers, name)
    for model in models.values():
        check_roles(model["x-producer"], model["title"])
        check_roles(",".join(model["x-consumers"]), model["title"])
    for key, source, *_ in cfg["checks"]:
        check_roles(source, key)
    messages = {name + "." + key: prop for name, model in models.items()
                for key, prop in model["properties"].items()}
    stored = {name + "." + col: (typ, not (mandatory or pk)) for name in cols
              for col, typ, mandatory, pk in db.execute(
                  'SELECT name,type,"notnull",pk FROM pragma_table_xinfo(?)', (name,))}
    missing = {"db." + k for k, (_, blank) in stored.items() if blank}
    missing |= {"msg." + k for k, prop in messages.items() if nullable(prop)}
    absence = {}
    for kind, why, names in cfg["absence"]:
        ensure(kind in CLASSES and why.strip() and names.split(), "Fraværsregel")
        for name in names.split():
            ensure(name not in absence, "Dobbel fraværsregel: " + name)
            absence[name] = (kind, why)
    ensure(missing == absence.keys(), "Fraværsregler: " + str(sorted(missing ^ absence.keys())))

    links = {}
    for name, dest, fields, readers in cfg["bindings"]:
        ensure(all(v.strip() for v in readers.split(",")) and fields.split(), "Mottaker: " + name)
        check_roles(readers, name)
        for pair in fields.split():
            col, _, prop = pair.partition(":")
            key = name + "." + col
            ensure(key in stored and key not in links, "Feltkobling: " + key)
            if dest.startswith("@"):
                ensure(dest[1:].strip() and not prop, key)
                target = dest
            else:
                parent, _, model = dest.rpartition("/")
                if parent:
                    outer = messages.get(parent, {})
                    ensure(nullable(outer) and outer.get("anyOf", [{}])[0].get("$ref") ==
                           "#/$defs/" + model, "Underobjekt: " + dest)
                target = model + "." + (prop or col)
                ensure(target in messages, "Ukjent mål: " + target)
                field = messages[target]
                kind = field.get("anyOf", [field])[0]["type"]
                ensure(stored[key][0] == {"string": "TEXT", "integer": "INTEGER",
                                          "boolean": "INTEGER"}.get(kind), key + " → " + target)
                ensure(not stored[key][1] or nullable(field) or parent, "Mister null: " + key)
                if parent:
                    target = parent + "/" + target
            links[key] = (target, readers)
    ensure(links.keys() == stored.keys(), "Mangler feltkobling: " + str(sorted(stored.keys() - links.keys())))

    derived = set()
    for key, sources, method, ids in cfg["derived"]:
        ensure(key in messages and key not in derived and method.strip(), key)
        ensure(key not in {target for target, _ in links.values()}, "Avledet og lagret: " + key)
        ensure(sources.split() and set(sources.split()) <= stored.keys(), key)
        ensure(ids.split() and set(ids.split()) <= rules, key)
        derived.add(key)
    ensure({"Gjenoppretting.delta_ms", "Gjenoppretting.phase_duration_ms"} <= derived, "Omstart")
    ensure(used == set(roles), "Ubrukt rolle: " + str(sorted(set(roles) - used)))
    ensure(len({key for key, _ in cfg["required_consumers"]}) == len(cfg["required_consumers"])
           and {"Gjenoppretting.delta_ms", "Prøve.status", "Kontroll.checks"} <=
           {key for key, _ in cfg["required_consumers"]}, "Manglende kontroll av mottaker")
    check_edges(cfg, messages, models)
    return links, absence


def check_edges(cfg, messages, models):
    """Compare required usage against the declared contract in a separate, disposable SQL catalog."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE declared(field TEXT, reader TEXT, PRIMARY KEY(field, reader)) STRICT;
            CREATE TABLE expected(field TEXT, reader TEXT, PRIMARY KEY(field, reader)) STRICT;
            CREATE VIEW gaps AS SELECT * FROM expected EXCEPT SELECT * FROM declared;
        """)
        for key in messages:
            model = models[key.split(".")[0]]
            readers = model["x-consumers"]
            ensure(model["x-producer"].strip() and readers and all(r.strip() for r in readers), key)
            db.executemany("INSERT INTO declared VALUES (?,?)", [(key, r) for r in readers])
        for key, readers in cfg["required_consumers"]:
            ensure(key in messages and readers.split(), key)
            db.executemany("INSERT INTO expected VALUES (?,?)", [(key, r) for r in readers.split()])
        gaps = db.execute("SELECT * FROM gaps ORDER BY field,reader").fetchall()
        ensure(not gaps, "Mangler mottaker: " + str(gaps))


def control_pages(db, cols, cfg, req, schema, page, table):
    links, absence = inventory(db, cols, cfg, req, schema)
    summary = page("D17 – Systemkontroll", "controls.yaml")
    summary += ("Dette er **forventede prøver**, ikke utførte HA-kontroller. "
                "[D16](D16.md) beskriver beslutningen og [D10](D10.md) beviskravene. "
                "Begge = lesekontroll og førkontroll. Start = bare førkontroll. "
                "Konsekvens gjelder også hvis prøven ikke kan utføres.\n\n")
    summary += table(["ID", "Kilde", "Sett", "Ved avvik", "Krav", "Metode", "Forventning", "Tiltak"], [
        (key, source, "Begge" if scope == "both" else "Start", "Sperr" if policy == "block" else "Varsle",
         ids, method, target, remedy)
        for key, source, scope, policy, ids, method, target, remedy in cfg["checks"]])
    summary += "\n## Rolleordbok for D06 og D14e\n\n"
    summary += "En rolle navngir brukeren, modulen, funksjonen eller visningen i dataflyten. Ikke et krav om egne kodepakker.\n\n"
    summary += table(["Ansvarsområde", "Roller"], cfg["roles"])
    summary += "\n## Utvalgte avhengigheter som byggkontrollen krever\n\n"
    summary += table(["Melding.felt", "Må minst leses av"], cfg["required_consumers"])
    summary += ("\n## Forventet skjema fra designkilden\n\n"
                "Referansen er skapt i minnet fra [SQL](../spec/storage.sql), ikke fra en installasjon. "
                "SHA-256 gjelder UTF-8 av hver CREATE-definisjon slik SQLite lagrer den. "
                "Også tekstendringer kan kreve gjennomgang. Interne SQLite-objekter er ikke med.\n\n")
    summary += table(["Objekt", "Versjon eller SHA-256"], snapshot(db).items())
    nulls = page("D17a – Når er null riktig?", "controls.yaml")
    counts = {p: sum(k.startswith(p + ".") for k in absence) for p in ("db", "msg")}
    nulls += (f"{counts['db']} kolonner i [D14e](D14e.md) og {counts['msg']} meldingsfelt i [D06](D06.md). "
              "Alle nøkler i en melding er obligatoriske. Null er ikke tallet 0, en tom liste eller et "
              "utelatt felt. SQL og kontraktens vilkår gjelder i tillegg til forklaringen.\n")
    for prefix, heading in (("db", "SQLite"), ("msg", "Meldinger")):
        nulls += "\n## " + heading + "\n\n"
        nulls += table(["Felt", "Fravær", "Vilkår"], [
            (name.split(".", 1)[1], CLASSES[kind], reason)
            for name, (kind, reason) in sorted(absence.items()) if name.startswith(prefix + ".")])
    return links, {"D17": summary, "D17a": nulls}
