"""A private JSON journal per brew. Publish complete files with same-directory rename."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from .contracts import Contracts, Fault, ROOT, VERSION, encode
from .editor import validate
from .report import render
from .timeline import Timeline

SAMPLE = "referansetemplate-2026-09-26-IPL-schema-1.0.json"
NONE = "Ingen valgt"
EMPTY = "Ingen sesjoner"
VALID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,210}\.json")
REPORT = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]*-(?:historisk-rapport|brewday-report)\.html")


def atomic(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
            handle.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def size(files):
    total = sum(p.stat().st_size for p in files)
    if total < 1024:
        return f"{total} B"
    return f"{total / 1024:.1f} KiB" if total < 1048576 else f"{total / 1048576:.1f} MiB"


def files(folder, pattern):
    return sorted((p for p in folder.iterdir() if pattern.fullmatch(p.name)
                   and not p.is_symlink() and p.is_file()), key=lambda p: p.stat().st_mtime_ns, reverse=True)


class Archive:
    def __init__(self, root, zone):
        self.zone = ZoneInfo(zone)
        self.contracts = Contracts()
        self.root = root
        self.current = root / "current.json"
        self.sessions, self.reports = root / "sessions", root / "reports"
        self.templates, self.backups = root / "templates", root / "template-backups"
        self.dirs = (root, self.sessions, self.reports, self.templates, self.backups)
        new = not self.templates.exists()
        for folder in self.dirs:
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        if new:
            atomic(self.templates / SAMPLE, (ROOT / SAMPLE).read_bytes())
        self.catalog()

    def local(self, ms, fmt=None):
        stamp = datetime.fromtimestamp(ms / 1000, self.zone)
        return stamp.strftime(fmt) if fmt else stamp.isoformat(timespec="seconds")

    def stamp(self, now):
        return self.local(now, "%Y-%m-%d.%H-%M-%S")

    def read_template(self, name):
        path = self.templates / name
        if len(name) > 160 or not VALID.fullmatch(name) or path.is_symlink() or path.stat().st_size > 5242880:
            raise ValueError("Ugyldig templatefil")
        raw = path.read_bytes()
        plan, warnings = validate(self.contracts, raw)
        return plan, warnings, sha256(raw).hexdigest(), path.stat().st_mtime_ns // 1000000

    def catalog(self):
        self.options, self.invalid = [NONE], []
        for p in sorted(files(self.templates, VALID)):
            try:
                self.read_template(p.name)
                self.options.append(p.name)
            except (OSError, ValueError, Fault) as exc:
                self.invalid.append(f"{p.name}: {exc}")

    def verify(self, name, digest):
        if not name or name == NONE:
            raise ValueError("Velg en template før bryggestart")
        path = self.templates / name
        if not VALID.fullmatch(name) or path.is_symlink() or not path.is_file():
            raise ValueError("Valgt templatefil mangler")
        if path.stat().st_size > 5242880 or sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Valgt templatefil er endret på disk")
        return path

    def save(self, name, digest, plan, now):
        raw = json.dumps(plan, indent=2, ensure_ascii=False, allow_nan=False).encode() + b"\n"
        validate(self.contracts, raw)
        path = self.verify(name, digest)
        original = path.read_bytes()
        if sha256(original).hexdigest() != digest:
            raise ValueError("Filen ble endret under lagring")
        atomic(self.backups / f"{now}-{digest[:12]}-{name}", original)
        self.verify(name, digest)
        atomic(path, raw)
        return sha256(raw).hexdigest(), path.stat().st_mtime_ns // 1000000

    def read(self, path):
        if path.is_symlink():
            raise ValueError("Ugyldig journalfil")
        data = json.loads(path.read_bytes())
        if (data["schema"] != 1 or not VALID.fullmatch(data["id"] + ".json")
                or not VALID.fullmatch(data["file"]) or data["events"][0]["kind"] != "started"
                or data["sha256"] != sha256(encode(data["events"])).hexdigest()
                or data["plan_sha256"] != sha256(encode(data["plan"])).hexdigest()):
            raise ValueError("Journalen kan ikke verifiseres")
        validate(self.contracts, encode(data["plan"]))
        view = Timeline(data["plan"], data["events"], data["events"][-1]["at"])
        if not view.active and view.end is None:
            raise ValueError("Journalen mangler aktiv fase eller avslutning")
        return data

    def persist(self, session):
        session["sha256"] = sha256(encode(session["events"])).hexdigest()
        atomic(self.current, encode(session))

    def finish(self, session):
        path = self.sessions / (session["id"] + ".json")
        if path.exists():
            raise ValueError("Sesjonen finnes allerede i arkivet")
        self.persist(session)
        os.replace(self.current, path)

    def report(self, session, now, historical=False):
        stem = session["id"] if historical else session["file"][:-5]
        suffix = "historisk-rapport" if historical else "brewday-report"
        name = f"{self.stamp(now)}-{stem}-{suffix}.html"
        if (self.reports / name).exists():
            name = f"{now}-{stem}-{suffix}.html"
        atomic(self.reports / name, render(session, now, self.local))
        return name

    def scan(self, now, session, name, digest):
        checks = []
        def check(group, title, method, target, result, good=True, block=True):
            checks.append(dict(group=group, name=title, method=method, target=str(target), result=str(result),
                               status="OK" if good else "Feil" if block else "Advarsel", blocks_start=block and not good,
                               conclusion="OK" if good else str(result), remediation="" if good else "Kontroller " + str(target)))
        check("Runtime", "Runtime og versjoner", "Leste integrasjonens versjon", "Home Assistant", VERSION)
        check("Runtime", "Tidssone", "Leste HAs tidssone", "Home Assistant", self.zone)
        for d in self.dirs:
            ok = os.access(d, os.R_OK | os.W_OK | os.X_OK)
            check("Lagring", d.name, "Kontrollerte tilgang", d, "Tilgjengelig" if ok else "Mangler tilgang", ok)
        disk = shutil.disk_usage(self.root)
        check("Lagring", "Diskplass", "Leste ledig plass", self.root, f"{disk.free // 1048576} MiB",
              disk.free >= 51200 * 1024 and disk.used / disk.total < .99)
        check("Template", "Templatekatalog", "Validerte JSON", self.templates,
              " | ".join(self.invalid) or f"{len(self.options)-1} gyldige", not self.invalid, False)
        try:
            self.verify(name, digest)
            result, ok = "Uendret", True
        except ValueError as exc:
            result, ok = str(exc), False
        check("Template", "Aktiv template", "Kontrollerte SHA-256", name, result, ok, name != NONE)
        sessions = files(self.sessions, VALID)
        counts, history = Counter(), []
        for p in sessions:
            try:
                data = self.read(p)
                counts[data["outcome"]] += 1
                history.append(p.stem)
            except (ValueError, KeyError, TypeError, IndexError, OSError, Fault):
                counts["unfinished" if p.name.endswith("-ufullfort.json") else "unclassified"] += 1
        if session:
            sessions.append(self.current)
            counts[session["outcome"]] += 1
            history.insert(0, session["id"])
        self.history = history or [EMPTY]
        check("Sesjon", "Sesjonsarkiv", "Kontrollerte journaler", self.sessions,
              f"{len(sessions)} sesjoner", not counts["unclassified"], False)
        reports = files(self.reports, REPORT)
        summary = dict(total_count=len(reports), total_size=size(reports))
        for mode, hist in (("ordinary", False), ("historical", True)):
            rows = [p for p in reports if p.name.endswith("-historisk-rapport.html") == hist]
            summary[mode + "_count"] = len(rows)
            summary[mode + "_latest_filename"] = rows[0].name if rows else None
            summary[mode + "_latest_url"] = None
            summary[mode + "_public_copy_ok"] = None if not rows else rows[0].is_file()
        errors = sum(c["status"] == "Feil" for c in checks)
        warnings = sum(c["status"] == "Advarsel" for c in checks)
        self.ready = not errors and name != NONE
        self.values = dict(systemkontroll="FEIL" if errors else "ADVARSEL" if warnings else "OK",
                           sesjonsarkiv=f"{len(sessions)} sesjoner · {size(sessions)}",
                           rapportarkiv=f"{len(reports)} rapporter · {summary['total_size']}")
        self.attrs = dict(rapportarkiv=summary, sesjonsarkiv=dict(total_count=len(sessions), total_size=size(sessions),
            **{k + "_count": counts[k] for k in ("active", "completed", "ended", "unfinished", "unclassified")}),
            systemkontroll=dict(checked_at=self.local(now), checks_json=json.dumps(checks, ensure_ascii=False),
                ok_count=len(checks)-errors-warnings, warning_count=warnings, error_count=errors,
                start_summary="Tillatt" if self.ready else "Sperret" if errors else "Velg template"))
