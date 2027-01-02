"""A private JSON journal per brew. Publish complete files with same-directory rename."""
from collections import Counter
from datetime import datetime
import json
import os
import re
import shutil
from zoneinfo import ZoneInfo

from .contracts import Contracts, Fault, ROOT, VERSION
from .report import render

SAMPLE = "referansetemplate-2026-09-26-IPL-schema-1.0.json"
NONE = "Ingen valgt"
EMPTY = "Ingen sesjoner"
from .bundles import VALID, SID, atomic, directory, ensure, Bundles
from .journal import Journal
REPORT = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]*-(?:historisk-rapport|brewday-report)\.html")


def size(files):
    total = sum(p.stat().st_size for p in files)
    if total < 1024:
        return f"{total} B"
    return f"{total / 1024:.1f} KiB" if total < 1048576 else f"{total / 1048576:.1f} MiB"


def files(folder, pattern):
    return sorted((p for p in folder.iterdir() if pattern.fullmatch(p.name)
                   and not p.is_symlink() and p.is_file()), key=lambda p: p.stat().st_mtime_ns, reverse=True)


class Archive(Bundles, Journal):
    def __init__(self, root, zone):
        self.zone = ZoneInfo(zone)
        self.contracts = Contracts()
        self.root = root
        self.state = root / "state"
        self.current = self.state / "current_state.json"
        self.sessions = root / "sessions"
        self.templates, self.backups = root / "templates", root / "template-versions"
        self.dirs = (root, self.state, self.sessions, self.templates, self.backups)
        new = not self.templates.exists()
        root.parent.mkdir(parents=True, exist_ok=True)
        for folder in self.dirs:
            directory(folder, True)
        if new:
            atomic(directory(self.folder(SAMPLE), True) / SAMPLE, (ROOT / SAMPLE).read_bytes())
        self.clock_warning = False
        self.catalog()
        self.inspect()

    def local(self, ms, fmt=None):
        stamp = datetime.fromtimestamp(ms / 1000, self.zone)
        return stamp.strftime(fmt) if fmt else stamp.isoformat(timespec="seconds")

    def stamp(self, now):
        return self.local(now, "%Y-%m-%d.%H-%M-%S")

    def catalog(self):
        self.options, self.invalid, self.interrupted = [NONE], [], []
        for p in sorted(self.templates.iterdir()):
            if p.name.startswith(".previous-"):
                self.interrupted.append(p.name)
            name = p.name + ".json"
            try:
                self.read_template(name)
                self.options.append(name)
            except (OSError, ValueError, Fault) as exc:
                self.invalid.append(f"{p.name}: {exc}")

    def reports_for(self, sid):
        return directory(self.directory_for(sid) / "reports")

    def report_files(self):
        paths = []
        for sid in self.records:
            try:
                paths.extend(files(self.reports_for(sid), REPORT))
            except (ValueError, OSError):
                continue
        return sorted(paths, key=lambda p: p.stat().st_mtime_ns, reverse=True)

    def report(self, session, now, historical=False):
        stem = session["id"] if historical else session["file"][:-5]
        suffix = "historisk-rapport" if historical else "brewday-report"
        name = f"{self.stamp(now)}-{stem}-{suffix}.html"
        dest = self.reports_for(session["id"]) / name
        ensure(not dest.exists() and not any(p.name == name for p in self.report_files()),
               "Rapportnavnet er i bruk. Vent til neste sekund.")
        atomic(dest, render(session, now, self.local), replace=False)
        return name

    def scan(self, now, session, name, digest):
        self.inspect()
        self.catalog()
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
            if name == NONE:
                result, ok = "Ingen valgt", True
            elif session:
                result, ok = "Sesjonskopi", not self.problem
            else:
                self.verify(name, digest)
                result, ok = "Uendret", True
        except (ValueError, OSError, Fault) as exc:
            result, ok = str(exc), False
        check("Template", "Aktiv template", "Kontrollerte SHA-256", name, result, ok, name != NONE)
        check("Sesjon", "Peker og journal", "Kontrollerte operasjoner, forsøk og filkopier",
              self.current, self.problem or "Samsvar", not self.problem)
        check("Sesjon", "Vedlegg og restfiler", "Sammenlignet filer og journal", self.sessions,
              " · ".join(self.orphans) or "Samsvar", not self.orphans, False)
        check("Tid", "Systemklokke", "Sammenlignet med siste registrering", "HA",
              "Klokken har gått bakover" if self.clock_warning else "OK", not self.clock_warning, False)
        counts = Counter(self.records.values())
        self.history = sorted([sid for sid in self.records if self.records[sid] not in
                               ("unfinished","unclassified")], reverse=True) or [EMPTY]
        sessions = [p for p in self.sessions.rglob("*") if p.is_file() and not p.is_symlink()]
        reports = self.report_files()
        summary = dict(total_count=len(reports), total_size=size(reports))
        for mode, hist in (("ordinary", False), ("historical", True)):
            rows = [p for p in reports if p.name.endswith("-historisk-rapport.html") == hist]
            summary[mode + "_count"] = len(rows)
            summary[mode + "_latest_filename"] = rows[0].name if rows else None
            summary[mode + "_latest_url"] = None
            summary[mode + "_public_copy_ok"] = None if not rows else rows[0].is_file()
        errors = sum(c["status"] == "Feil" for c in checks)
        warnings = sum(c["status"] == "Advarsel" for c in checks)
        self.checks = checks
        self.ready = not errors and name != NONE
        self.values = dict(systemkontroll="FEIL" if errors else "ADVARSEL" if warnings else "OK",
                           sesjonsarkiv=f"{len(self.records)} sesjoner · {size(sessions)}",
                           rapportarkiv=f"{len(reports)} rapporter · {summary['total_size']}")
        self.attrs = dict(rapportarkiv=summary, sesjonsarkiv=dict(total_count=len(self.records), total_size=size(sessions),
            **{k + "_count": counts[k] for k in ("active", "completed", "ended", "unfinished", "unclassified")}),
            systemkontroll=dict(checked_at=self.local(now), checks_json=json.dumps(checks, ensure_ascii=False),
                ok_count=len(checks)-errors-warnings, warning_count=warnings, error_count=errors,
                start_summary="Tillatt" if self.ready else "Sperret" if errors else "Velg template"))
