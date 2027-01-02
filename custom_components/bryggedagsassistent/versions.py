"""Template identity, inventory, version ZIPs and explicitly approved repairs."""

from datetime import datetime
from importlib.metadata import PackageNotFoundError, version
import shutil
from uuid import uuid4, uuid5, NAMESPACE_URL
from zipfile import ZipFile, BadZipFile

from .bundles import (
    ensure,
    directory,
    sha,
    read_file,
    media,
    media_name,
    decode,
    VALID,
    SID,
    MAX_BUNDLE,
    MAX_FILE,
    sync,
)
from .contracts import encode, VERSION
from .editor import validate
from .journal import ERRORS

FIELDS = ("template_id", "revision", "created_at", "updated_at", "derived_from")
LIMIT = MAX_BUNDLE + 1048576


def validate_identity(doc):
    from uuid import UUID

    if not any(k in doc for k in FIELDS):
        return

    def check(row):
        ensure(
            type(row) is dict
            and type(row["template_id"]) is str
            and str(UUID(row["template_id"])) == row["template_id"]
            and type(row["revision"]) is int
            and 1 <= row["revision"] < 2**53,
            "Ugyldig versjon",
        )

    check(doc)
    for k in ("created_at", "updated_at"):
        ensure(datetime.fromisoformat(doc[k]).tzinfo, "Mangler tidssone")
    src = doc["derived_from"]
    if src is not None:
        check(src)
        ensure(
            set(src) == {"template_id", "revision", "name"}
            and VALID.fullmatch(src["name"] + ".json")
            and src["template_id"] != doc["template_id"],
            "Feil i opphav",
        )
    for k in FIELDS:
        del doc[k]


def meta(a, filename, doc, ms):
    if "template_id" in doc:
        return {k: doc[k] for k in FIELDS}
    # Read-only identity for files predating versioning. No write on scan/open.
    key = filename + ":" + sha(encode(doc)) + ":" + str(ms)
    return dict(
        template_id=str(uuid5(NAMESPACE_URL, key)),
        revision=1,
        created_at=a.local(ms),
        updated_at=a.local(ms),
        derived_from=None,
    )


def origin(info, name):
    return dict(template_id=info["template_id"], revision=info["revision"], name=name[:-5])


def versioned(a, doc, now, previous=None, source=None):
    stamp = a.local(now)
    info = (
        dict(previous, updated_at=stamp, revision=previous["revision"] + 1)
        if previous
        else dict(
            template_id=str(uuid4()), revision=1, created_at=stamp, updated_at=stamp, derived_from=source
        )
    )
    return dict(doc, **info, schema_version="2.0", files=doc.get("files", {}))


def summary(doc):
    phases = [p for p in doc.get("phases", []) if p["enabled"]]
    points = [i for p in phases for i in p["items"] if i["enabled"]]
    return [
        len(phases),
        len(points),
        sum(t["enabled"] for t in doc.get("timers", [])),
        sum("procedure" in r for r in phases + points),
        len(doc.get("files", {})),
    ]


def inspect_folder(a, name, stage=None):
    """Report deviations without relaxing the strict brewing/export validation."""
    folder = directory(stage or a.folder(name))
    path = folder / name
    raw = read_file(path, 5242880)
    doc, _ = validate(a.contracts, raw)
    saved = path.stat().st_mtime_ns // 1000000
    expected = doc.get("files", {})
    sizes, actual, problems = {}, {}, []
    total = len(raw)
    for p in sorted(folder.iterdir()):
        if p.name == name:
            continue
        data = read_file(p)
        total += len(data)
        ensure(total <= MAX_BUNDLE and len(actual) < 256, "For stor mappe. Kontroller filene manuelt.")
        sizes[p.name] = len(data)
        actual[p.name] = sha(data)
        try:
            media(p.name, data)
            kind = (
                "extra" if p.name not in expected else "changed" if actual[p.name] != expected[p.name] else ""
            )
        except ValueError:
            # Unknown regular files can be preserved in a raw version but never served as media.
            ensure(
                "\\" not in p.name and ":" not in p.name and len(p.name.encode()) <= 255,
                "Ugyldig filnavn. Kontroller mappen manuelt.",
            )
            kind = "invalid"
        if kind:
            problems.append(dict(name=p.name, kind=kind))
    problems.extend(dict(name=n, kind="missing") for n in sorted(expected) if n not in actual)
    token = sha(encode([sha(raw), actual]))
    return dict(
        file=name,
        **meta(a, name, doc, saved),
        stats=summary(doc),
        bytes=total,
        sizes=sizes,
        actual=actual,
        expected=expected,
        problems=problems,
        token=token,
        digest=sha(raw),
    ), doc


def version_path(a, name):
    ensure(isinstance(name, str) and name.endswith(".zip") and SID.fullmatch(name[:-4]), "Ugyldig versjon")
    return directory(a.backups) / name


def signature(path):
    ensure(path.is_file() and not path.is_symlink(), "Mangler versjon")
    s = path.stat()
    return sha(encode([path.name, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_ino]))


def archived(a, path):
    sig = signature(path)
    with ZipFile(path) as z:
        row = decode(z.comment)
        ensure(
            row["file"] == path.name[20:-4] + ".json" and type(row["problems"]) is list, "Ukjent arkivformat"
        )
        validate_identity({k: row[k] for k in FIELDS})
        ensure(
            type(row["stats"]) is list
            and len(row["stats"]) == 5
            and all(type(v) is int and v >= 0 for v in row["stats"])
            and type(row["archived"]) is int
            and type(row["why"]) is str
            and all(
                type(p["name"]) is str and p["kind"] in ("extra", "missing", "changed", "invalid")
                for p in row["problems"]
            ),
            "Ugyldige versjonsmetadata",
        )
        ensure(len(z.infolist()) <= 257, "For mange filer")
        row["sizes"] = {i.filename: i.file_size for i in z.infolist() if i.filename != row["file"]}
    return dict(row, aid=path.name, bytes=path.stat().st_size, token=sig)


def inventory(b):
    a = b.archive
    rows, versions, issues = [], [], []
    for p in sorted(directory(a.templates).iterdir()):
        try:
            name = p.name + ".json"
            doc, _, digest, saved = a.read_template(name)
            sizes = {n: (p / n).stat().st_size for n in doc.get("files", {})}
            rows.append(
                dict(
                    file=name,
                    **meta(a, name, doc, saved),
                    stats=summary(doc),
                    sizes=sizes,
                    digest=digest,
                    problems=[],
                    bytes=sum(sizes.values()) + (p / name).stat().st_size,
                )
            )
        except ERRORS:
            try:
                rows.append(inspect_folder(a, name)[0])
            except ERRORS as exc:
                issues.append(
                    dict(file=p.name, error=str(exc) if not isinstance(exc, OSError) else "Lesefeil")
                )
    for p in sorted(directory(a.backups).glob("*.zip"), reverse=True):
        try:
            versions.append(archived(a, version_path(a, p.name)))
        except (*ERRORS, BadZipFile):
            issues.append(dict(file=p.name, error="Kan ikke lese versjon. Kontroller ZIP-filen manuelt."))
    return dict(
        rows=rows,
        versions=versions,
        issues=issues,
        locked=bool(b.session or b.error or a.current.exists() or b.editor and b.editor.dirty),
    )


def checked_versions(a, items):
    ensure(isinstance(items, list) and items, "Velg versjon")
    paths = []
    for item in items:
        path = version_path(a, item["aid"])
        ensure(
            path not in paths and signature(path) == item["token"], "Utvalget er endret. Last inn på nytt."
        )
        paths.append(path)
    return paths


def archived_media(path, name):
    media_name(name)
    try:
        with ZipFile(path) as z:
            i = z.getinfo(name)
            ensure(i.file_size <= MAX_FILE, "Vedlegget er for stort")
            raw = z.read(i)
    except (BadZipFile, KeyError, RuntimeError, EOFError) as exc:
        raise ValueError("Uleselig versjonsvedlegg") from exc
    media(name, raw)
    return raw


def repair_plan(a, row, doc, choices, scratch):
    files = dict(doc.get("files", {}))
    nodes = [n for phase in doc["phases"] for n in [phase, *phase["items"]]]
    attachments = {}
    ensure(len(choices) == len(row["problems"]) > 0, "Ta stilling til alle avvik")
    for problem, choice in zip(row["problems"], choices):
        n, kind = problem["name"], problem["kind"]
        how = choice["action"]
        ensure(choice["name"] == n, "Avvik er endret")
        if how == "archive" and n not in files:
            continue
        if how == "link" and kind == "extra":
            index = choice["index"]
            ensure(type(index) is int and 0 <= index < len(nodes), "Velg fase eller fasepunkt")
            node = nodes[index]
            proc = node.setdefault(
                "procedure",
                dict(title=node.get("title") or node.get("name") or "Prosedyre", steps=[], attachments=[]),
            )
            proc["attachments"].append(n)
            files[n] = row["actual"][n]
        elif how == "accept" and kind == "changed":
            files[n] = row["actual"][n]
        elif how == "unlink" and n in files:
            for node in nodes:
                proc = node.get("procedure")
                if proc and n in proc["attachments"]:
                    proc["attachments"].remove(n)
                    if not proc["steps"] and not proc["attachments"]:
                        del node["procedure"]
            del files[n]
        elif how in ("upload", "recover") and n in files:
            if how == "recover":
                (path,) = checked_versions(a, [choice])
                ensure(archived(a, path)["template_id"] == row["template_id"], "Feil template")
                data = archived_media(path, n)
                ensure(sha(data) == files[n], "Versjonen har en annen kontrollsum")
            else:
                media_name(n)
                data = read_file(scratch / n)
                ensure(sha(data) == choice["digest"], "Last opp filen på nytt")
            files[n] = media(n, data)
            attachments[n] = data
        else:
            raise ValueError("Velg hvordan filavviket skal håndteres")
    doc.update(schema_version="2.0", files=files)
    return doc, attachments


def diagnostics(b, now):
    a = b.archive
    try:
        ha = version("homeassistant")
    except PackageNotFoundError:
        ha = "ukjent"
    info = inventory(b)
    for item in info["issues"]:
        item["error"] = "Uleselig fil, ugyldig struktur eller navn"
    for row in info["rows"]:
        if not row["problems"]:
            files = a.read_template(row["file"])[0].get("files", {})
            row.update(expected=files, actual=files)
    for row in info["versions"]:
        for key in set(row) - {
            "aid",
            "file",
            "sizes",
            "revision",
            "archived",
            "bytes",
            "problems",
            "template_id",
        }:
            del row[key]
    # Whitelist only. Never serialize the controller, entity values, journal data or user comments.
    return encode(
        dict(
            brewday=VERSION,
            home_assistant=ha,
            at=a.local(now),
            zone=str(a.zone),
            free_bytes=shutil.disk_usage(a.root).free,
            pointer=a.current.is_file(),
            journal=dict(active=bool(b.session), seq=(b.session or {}).get("seq"), error=bool(b.error)),
            checks=[
                {
                    k: v
                    for k, v in c.items()
                    if k in ("group", "name", "ok", "level", "status", "blocks_start")
                }
                for c in a.checks
            ],
            **info,
        )
    )


def restore_deviation(a, path, entry, name, now):
    """Recover a pre-repair folder under a new identity. It remains blocked until reviewed."""
    from pathlib import Path
    import tempfile
    from .bundles import atomic, space

    target = a.folder(name)
    ensure(
        not any(p.name.casefold() == target.name.casefold() for p in a.templates.iterdir()),
        "Navnet er i bruk",
    )
    temp = Path(tempfile.mkdtemp(prefix=".new-", dir=a.templates))
    try:
        with ZipFile(path) as z:
            items = z.infolist()
            ensure(len(items) <= 257 and sum(i.file_size for i in items) <= MAX_BUNDLE, "For stor ZIP")
            space(temp, sum(i.file_size for i in items))
            for i in items:
                n = i.filename
                ensure(
                    n == i.orig_filename
                    and n not in (".", "..", "")
                    and "/" not in n
                    and "\\" not in n
                    and ":" not in n
                    and i.file_size <= MAX_FILE
                    and not i.flag_bits & 1,
                    "Ugyldig fil i versjon",
                )
                raw = z.read(i)
                if n == entry["file"]:
                    doc, _ = validate(a.contracts, raw)
                    raw = encode(versioned(a, doc, now, source=origin(entry, n)))
                    n = name
                atomic(temp / n, raw, replace=False)
        row, _ = inspect_folder(a, name, temp)
        ensure(row["problems"] == entry["problems"], "Innholdet i versjonen er endret")
        ensure(not target.exists() and not target.is_symlink(), "Målet finnes")
        temp.rename(target)
        sync(a.templates)
    except (BadZipFile, RuntimeError, EOFError, NotImplementedError) as exc:
        raise ValueError("Uleselig arkivert versjon") from exc
    finally:
        if temp.exists():
            shutil.rmtree(temp)
