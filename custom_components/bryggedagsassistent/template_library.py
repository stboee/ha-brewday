"""Whole schema-1.0 templates, accessed under the dashboard controller lock."""
from hashlib import sha256
import json
import os
from tempfile import NamedTemporaryFile

from .archive import NONE, SAMPLE, VALID, atomic
from .contracts import ROOT, encode
from .editor import validate


def duration(phase):
    """Smallest duration containing start+n and end-n. Offsets are not intervals."""
    return max([0, *(item["time"]["offset_min"] * (
        1 if item["time"]["reference"] == "phase_start" else -1
    ) for item in phase["items"] if item["enabled"])])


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


def create(archive, name, plan):
    """Publish a complete, flushed file without ever clobbering an existing entry."""
    raw = json.dumps(plan, ensure_ascii=False, indent=2, allow_nan=False).encode() + b"\n"
    validate(archive.contracts, raw)
    with NamedTemporaryFile(dir=archive.templates) as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
        try:
            os.link(f.name, archive.templates / name)
        except FileExistsError as exc:
            raise ValueError("Navnet er i bruk. Velg et annet navn.") from exc


def catalog(brew):
    a = brew.archive
    a.catalog()
    return dict(selected=brew.name if brew.name != NONE else None,
                names=[n for n in a.options if n != NONE], invalid=a.invalid,
                legacy_dirty=bool(brew.editor and brew.editor.dirty))


def read(archive, filename):
    check_name(filename)
    plan, _, rev, saved = archive.read_template(filename)
    return dict(file=filename, plan=plan, rev=rev, saved=saved)


def execute(brew, now, op, payload):
    """Run in the executor. Never mutate open/archived sessions or silently upgrade files."""
    a = brew.archive
    if brew.session or brew.error or a.current.exists():
        raise ValueError("Editoren er låst. Klargjør ny bryggedag før du redigerer.")
    if op == "list":
        return catalog(brew)
    if op == "sample":
        plan, _ = validate(a.contracts, (ROOT / SAMPLE).read_bytes())
        return dict(plan=plan)
    filename = payload.get("file")
    check_name(filename)
    if op == "open":
        return read(a, filename)
    if op not in ("create", "save", "delete"):
        raise ValueError("Ukjent handling.")
    if brew.editor and brew.editor.dirty:
        raise ValueError("Lagre eller forkast ventende endringer fra HA-entitetene først.")
    if op != "create":
        revision = payload.get("rev")
        if not isinstance(revision, str) or not revision:
            raise ValueError("Mangler versjon. Åpne filen på nytt.")
        try:
            path = a.verify(filename, revision)
        except (ValueError, OSError) as exc:
            raise ValueError("Templaten er endret eller slettet. Åpne på nytt eller velg Lagre som.") from exc
    if op == "delete":
        source = path.read_bytes()
        if sha256(source).hexdigest() != revision:
            raise ValueError("Templaten ble endret under sletting.")
        atomic(a.backups / f"{now}-deleted-{revision[:12]}-{filename}", source)
        a.verify(filename, revision).unlink()
        if brew.name == filename:
            brew.clear()
    else:
        plan = prepared(a.contracts, payload.get("plan"))
        if op == "create":
            create(a, filename, plan)
        else:
            a.save(filename, revision, plan, now)
        # Do not change a selection made in a different window.
        if brew.name in (NONE, filename):
            brew.load(filename)
    result = catalog(brew)
    brew.scan(now)
    if op != "delete":
        result.update(read(a, filename))
    return result
