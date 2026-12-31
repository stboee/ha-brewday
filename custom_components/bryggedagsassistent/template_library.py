"""Whole templates and attachments, accessed under the dashboard controller lock."""
from .archive import NONE, SAMPLE, VALID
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


def execute(brew, now, op, payload, attachments=None):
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
            a.verify(filename, revision)
        except (ValueError, OSError) as exc:
            raise ValueError("Templaten er endret eller slettet. Åpne på nytt eller velg Lagre som.") from exc
    if op == "delete":
        a.install(filename, revision, None, now)
        if brew.name == filename:
            brew.clear()
    else:
        plan = prepared(a.contracts, payload.get("plan"))
        a.install(filename, None if op == "create" else revision, plan, now, attachments)
        # Do not change a selection made in a different window.
        if brew.name in (NONE, filename):
            brew.load(filename)
    result = catalog(brew)
    brew.scan(now)
    if op != "delete":
        result.update(read(a, filename))
    return result
