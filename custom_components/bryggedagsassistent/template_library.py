"""Whole templates and attachments, accessed under the dashboard controller lock."""

from .archive import NONE, SAMPLE, VALID
from .contracts import ROOT, encode
from .editor import validate


def duration(phase):
    """Smallest duration containing start+n and end-n. Offsets are not intervals."""
    return max(
        [
            0,
            *(
                item["time"]["offset_min"] * (1 if item["time"]["reference"] == "phase_start" else -1)
                for item in phase["items"]
                if item["enabled"]
            ),
        ]
    )


def prepared(contracts, data):
    plan, _ = validate(contracts, encode(data))
    for phase in plan["phases"]:
        if phase["enabled"]:
            phase["duration_min"] = duration(phase)
    validate(contracts, encode(plan))
    return plan


def check_name(name):
    if not isinstance(name, str) or len(name) > 160 or not VALID.fullmatch(name):
        raise ValueError("Bruk filnavn med bokstaver a–z, tall, punktum, bindestrek eller understrek.")


def catalog(brew):
    a = brew.archive
    a.catalog()
    return dict(
        selected=brew.name if brew.name != NONE else None,
        names=[n for n in a.options if n != NONE],
        invalid=a.invalid,
        legacy_dirty=bool(brew.editor and brew.editor.dirty),
    )


def read(archive, filename):
    check_name(filename)
    plan, _, rev, saved = archive.read_template(filename)
    from .versions import meta

    return dict(file=filename, plan=plan, rev=rev, saved=saved, identity=meta(archive, filename, plan, saved))


def execute(brew, now, op, payload, attachments=None, scratch=None):
    """Library and archive mutations share the same session/dirty checks and lock."""
    from .bundles import ensure, unpack, read_file, sync
    from .versions import (
        meta,
        origin,
        versioned,
        checked_versions,
        LIMIT,
        inspect_folder,
        archived,
        repair_plan,
        FIELDS,
    )

    a = brew.archive
    if brew.session or brew.error or a.current.exists():
        raise ValueError("Editoren er låst. Klargjør ny bryggedag før du redigerer.")
    if op == "list":
        return catalog(brew)
    if op == "sample":
        plan, _ = validate(a.contracts, (ROOT / SAMPLE).read_bytes())
        return dict(plan=plan)
    if op == "open":
        return read(a, payload["file"])
    if brew.editor and brew.editor.dirty:
        raise ValueError("Lagre eller forkast ventende endringer fra HA-entitetene først.")
    if op == "purge":
        ensure(payload.get("confirmed") is True, "Bekreft permanent sletting")
        paths = checked_versions(a, payload["items"])
        ensure(
            payload.get("risk") is True or not any(archived(a, p)["problems"] for p in paths),
            "Bekreft at avvik kan være eneste eksemplar",
        )
        for p in paths:
            p.unlink()
        sync(a.backups)
        return {}
    name = payload["file"]
    check_name(name)
    if op in ("create", "restore"):
        source = None
        if op == "restore":
            (path,) = checked_versions(a, [payload])
            entry = archived(a, path)
            if entry["problems"]:
                from .versions import restore_deviation

                restore_deviation(a, path, entry, name, now)
                brew.scan(now)
                return catalog(brew)
            filename, plan, attachments = unpack(read_file(path, LIMIT), a.contracts)
            source = origin(entry, filename)
        else:
            plan = prepared(a.contracts, payload["plan"])
            base = payload.get("origin") or {}
            if base.get("file") and base.get("rev"):
                check_name(base["file"])
                # Allow saving a stale draft as an independent copy, retaining its original source.
                if base.get("identity"):
                    source = origin(base["identity"], base["file"])
                else:
                    a.verify(base["file"], base["rev"])
                    old, _, _, ms = a.read_template(base["file"])
                    source = origin(meta(a, base["file"], old, ms), base["file"])
            elif plan.get("template_id") and payload.get("importName"):
                check_name(payload["importName"])
                source = origin(plan, payload["importName"])
        a.install(name, None, versioned(a, plan, now, source=source), now, attachments)
    elif op == "delete" and payload.get("token"):
        ensure(payload.get("confirmed") is True, "Bekreft sletting av mappe med avvik")
        a.install(name, payload["token"], None, now, repair=True, why="Sletting")
        if brew.name == name:
            brew.clear()
    elif op == "resolve":
        row, old = inspect_folder(a, name)
        ensure(
            payload.get("confirmed") is True and row["token"] == payload["token"],
            "Avvik endret. Kontroller mappen på nytt.",
        )
        plan, files = repair_plan(a, row, old, payload["choices"], scratch)
        plan = versioned(a, plan, now, {k: row[k] for k in FIELDS})
        a.install(name, row["token"], plan, now, files, repair=True, why="Retting")
    else:
        digest = payload.get("rev")
        ensure(isinstance(digest, str) and digest, "Mangler versjon. Åpne filen på nytt.")
        try:
            a.verify(name, digest)
        except (ValueError, OSError) as exc:
            raise ValueError("Templaten er endret eller slettet. Åpne på nytt eller velg Lagre som.") from exc
        old, _, _, ms = a.read_template(name)
        info = meta(a, name, old, ms)
        if op == "delete":
            a.install(name, digest, None, now, why="Sletting")
            if brew.name == name:
                brew.clear()
        elif op in ("copy", "rename"):
            dest = payload["target"]
            check_name(dest)
            if op == "copy":
                files = {f: read_file(a.folder(name) / f) for f in old.get("files", {})}
                a.install(dest, None, versioned(a, old, now, source=origin(info, name)), now, files)
            else:
                a.install(dest, digest, versioned(a, old, now, info), now, source=name, why="Navneendring")
                if brew.name == name:
                    brew.load(dest)
            name = dest
        elif op == "save":
            plan = prepared(a.contracts, payload["plan"])

            def content(d):
                return {k: v for k, v in d.items() if k not in FIELDS}

            if content(plan) != content(old):
                a.install(name, digest, versioned(a, plan, now, info), now, attachments)
        else:
            raise ValueError("Ukjent handling.")
    if op != "delete" and brew.name == name:
        brew.load(name)
    brew.scan(now)
    result = catalog(brew)
    if op != "delete":
        result.update(read(a, name))
    return result
