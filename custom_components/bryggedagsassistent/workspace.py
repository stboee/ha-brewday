"""Administrative dashboard protocol. Called in executor under the same lock as HA commands."""
from base64 import b64decode, b64encode
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .bundles import (MAX_BUNDLE, MAX_FILE, atomic, directory, ensure, media, media_name,
                      pack, read_file, sha, sync, unpack)
from zipfile import ZipFile, BadZipFile
from .versions import (inventory, checked_versions, inspect_folder, archived_media,
                       archived, diagnostics, version_path as backup_path)
from .journal import ERRORS
from .template_library import execute

CHUNK = 192 * 1024
COMMANDS = set("start neste_fase tilbake bekreft_fasepunkt lagre_fasepunktkommentar pause fortsett avslutt "
               "generer_rapport generer_historisk_rapport oppdater_systemkontroll oppdater_templateliste "
               "klargjor_ny_bryggedag behold_siste_100_rapporter template historisk_sesjon".split())


def view_data(b, now, full=True):
    a, s = b.archive, b.session
    if s:
        now = max(s.get("last_ms", 0), now)
    v = b.view(now)
    key = [s["id"] if s else None, len(v.attempts), v.status, b.name, b.digest]
    snapshot = dict(key=key, now=now, zone=str(a.zone), elapsed=v.elapsed, status=v.status, error=b.error,
                    selected=b.name, ready=a.ready, name=b.name, start=v.start,
                    command=dict(name=b.command, at=b.processed, result=b.result, reason=b.message),
                    remaining=v.remaining, timers=list(v.timers()) if v.active else [],
                    revision=s["seq"] if s else 0)
    if full:
        reports = a.report_files()
        latest = next((p.name for p in reports if p.name.endswith("-brewday-report.html") and
                       (not s or p.parent.parent.name == s["id"])), None)
        snapshot.update(latest=latest, options=a.options, history=a.history, chosen=b.history, checks=a.checks,
                        checked=a.attrs["systemkontroll"]["checked_at"], messages=b.attrs["driftsmeldinger"]["messages"],
                        repair=a.repair, problem=a.problem, summaries=a.values,
                        reports=[p.name for p in reports], interrupted=a.interrupted,
                        backups=[dict(name=f.name,size=f.stat().st_size) for f in sorted(a.backups.glob("*.zip"), reverse=True)
                                 if f.is_file() and not f.is_symlink()],
                        disk=shutil.disk_usage(a.root)._asdict(), entities={k:str(b.values.get(k,"")) for k in b.spec})
    if v.active:
        snapshot.update(phase=v.phase["id"], done=list(v.done), paused=v.paused,
                        attempt=sum(row["phase"] == v.phase for row in v.attempts),
                        previous=(v.previous or {}).get("id"), manual=(v.manual or {}).get("id"), next=(v.upcoming or {}).get("id"),
                        note=v.note, notePhase=v.by_id[v.note["phase"]]["title"] if v.note else "")
        if full:
            snapshot.update(phases=[{**p, "items":[i for i in p["items"] if i["enabled"]]} for p in v.phases],
                            attempts=[dict(phase=r["phase"]["id"],end=r["end"]) for r in v.attempts],
                            uploads=[e for e in s["events"] if e["kind"]=="upload"])
    return snapshot


def observation(b, now, payload, data):
    now = max(now, (b.session or {}).get("last_ms",0))
    a, s, v = b.archive, b.session, b.view(now)
    ensure(not b.error and s and v.active, "Mangler aktiv sesjon")
    name, scope, caption = payload["name"], payload["scope"], payload["caption"]
    ensure(isinstance(caption, str) and len(caption)<=1024, "Ugyldig beskrivelse")
    file_hash = media(name, data)
    folder = directory(a.directory_for(s["id"]) / "uploads")
    ensure(all(f.name.casefold()!=name.casefold() for f in folder.iterdir()), "Filnavnet finnes allerede")
    event = dict(kind="upload", at=now, scope=scope, file=name, sha256=file_hash, caption=caption)
    ensure(scope in ("session","phase","point"), "Velg tilknytning")
    if scope != "session":
        event.update(phase=v.phase["id"], attempt=sum(i["phase"]==v.phase for i in v.attempts))
    if scope == "point":
        ensure(any(i["id"] == payload["point"] for i in v.items), "Feil fasepunkt")
        event.update(point=payload["point"])
    space_left = shutil.disk_usage(folder).free
    ensure(space_left > len(data) + 1048576, "For lite plass til vedlegg")
    atomic(folder / name, data, replace=False)
    candidate = {**s, "events": [*s["events"], event]}
    try:
        a.persist(candidate)
    except ERRORS as exc:
        b.error = f"Vedlegg uten sikker journalpost. {exc}"
        raise
    b.session = candidate
    b.receipt("Vedlegg lagret", now)


def asset(b, payload):
    a = b.archive
    source, name = payload["source"], payload["name"]
    if source == "versionFile":
        path, = checked_versions(a,[payload])
        return archived_media(path,name)
    if source == "deviation":
        row, _ = inspect_folder(a,payload["file"])
        ensure(row["token"]==payload["token"],"Mappen er endret")
        media_name(name)
        raw = read_file(a.folder(payload["file"])/name)
        media(name,raw)
        return raw
    if source == "report":
        path = next((p for p in a.report_files() if p.name == name), None)
        ensure(path, "Rapporten finnes ikke")
        return read_file(path)
    if source == "backup":
        if "token" in payload:
            checked_versions(a,[payload])
        return read_file(backup_path(a, name), MAX_BUNDLE+1048576)
    if source == "export":
        a.verify(name, payload["rev"])
        raw = pack(a.folder(name))
        unpack(raw,a.contracts)
        a.verify(name,payload["rev"])
        return raw
    media_name(name)
    if source == "template":
        plan, _, digest, _ = a.read_template(payload["template"])
        ensure(digest == payload["rev"], "Templaten er endret")
        folder = a.folder(payload["template"])
        expected = plan["files"][name]
    else:
        sid = payload["sid"]
        s = a.replay(sid)
        if source == "copy":
            folder = directory(a.directory_for(sid) / s["file"][:-5])
            expected = s["plan"]["files"][name]
        else:
            ensure(source == "upload", "Ukjent kilde")
            folder = directory(a.directory_for(sid) / "uploads")
            expected = next((e["sha256"] for e in s["events"] if e["kind"]=="upload" and e["file"]==name), None)
    data = read_file(folder / name)
    ensure(media(name, data) == expected, "Vedlegget er endret")
    return data


class Transfers:
    """One private, bounded scratch directory per connected editor. No client paths."""
    def __init__(self):
        self.tmp = TemporaryDirectory(prefix="brewday-")
        self.root = Path(self.tmp.name)

    def put(self, p):
        name = p["name"]
        if name != "bundle.zip":
            media_name(name)
        path = self.root / name
        chunk = b64decode(p["chunk"], validate=True)
        offset = p["offset"]
        ensure(0 < len(chunk) <= CHUNK and type(offset) is int and offset >= 0, "Ugyldig filblokk")
        if offset:
            ensure(path.stat().st_size == offset, "Overføringen er avbrutt")
        ensure(offset+len(chunk) <= (MAX_BUNDLE+1048576 if name=="bundle.zip" else MAX_FILE),
               "For stor fil")
        ensure(sum(f.stat().st_size for f in self.root.iterdir() if f!=path and f.name!=".out")
               +offset+len(chunk)<=MAX_BUNDLE+1048576, "For stor overføring")
        with path.open("ab" if offset else "wb") as handle:
            handle.write(chunk)
        return {}

    def attach(self, plan, a, p):
        result = {}
        for name, digest in plan.get("files", {}).items():
            media_name(name)
            staged = self.root / name
            if staged.is_file() and sha(raw:=read_file(staged)) == digest:
                result[name] = raw
            else:
                source = p.get("origin") or p
                ensure(source and source.get("file"), "Mangler vedlegg " + name)
                folder = directory(a.folder(source["file"]))
                raw = read_file(folder / name)
                ensure(media(name, raw)==digest, "Endret vedlegg " + name)
                result[name] = raw
        return result

    def run(self, b, now, op, p, drafts=False):
        a = b.archive
        if op == "inventory":
            return inventory(b)
        if op == "deviations":
            row, doc = inspect_folder(a,p["file"])
            nodes = [n for phase in doc["phases"] for n in [phase,*phase["items"]]]
            row["targets"] = [n["id"]+" · "+(n.get("title") or n.get("name") or "")+
                              (" · "+n["procedure"]["title"] if n.get("procedure") else "")
                              if n.get("title") or n.get("name") else "" for n in nodes]
            row["uses"] = {f:[n["procedure"]["title"] for n in nodes
                              if f in n.get("procedure",{}).get("attachments",[])] for f in row["expected"]}
            row["recover"] = {}
            for path in sorted(a.backups.glob("*.zip"),reverse=True):
                try:
                    v = archived(a,path)
                    if v["template_id"]!=row["template_id"]:
                        continue
                    for x in row["problems"]:
                        n=x["name"]
                        if n in row["expected"] and n in v["sizes"] and n not in row["recover"]:
                            if sha(archived_media(path,n))==row["expected"][n]:
                                row["recover"][n]=dict(aid=v["aid"],token=v["token"],revision=v["revision"])
                except (*ERRORS, BadZipFile):
                    continue
            return row
        if op == "state":
            state = view_data(b, now, p.get("full", True))
            state["dirty"] = drafts or bool(b.editor and b.editor.dirty)
            return state
        if op == "digest":
            media_name(p["name"])
            return dict(digest=media(p["name"],read_file(self.root / p["name"])))
        if op == "put":
            return self.put(p)
        if op == "get":
            out = self.root / ".out"
            offset = p["offset"]
            ensure(type(offset) is int and offset >= 0, "Feil posisjon")
            if offset==0 and p["source"]=="diagnostics":
                out.write_bytes(diagnostics(b, now))
            elif offset==0 and p["source"]=="versions":
                paths = checked_versions(a,p["items"])
                ensure(sum(f.stat().st_size for f in paths)<=MAX_BUNDLE,"Velg færre versjoner per ZIP (maks 256 MiB)")
                with ZipFile(out,"w") as z:
                    for f in paths:
                        z.write(f,f.name)
            elif offset == 0:
                raw = (read_file(self.root / p["name"]) if p["source"] == "draft" and media_name(p["name"])
                       else asset(b, p))
                out.write_bytes(raw)
            with out.open("rb") as f:
                f.seek(offset)
                chunk = f.read(CHUNK)
            return dict(chunk=b64encode(chunk).decode(), size=out.stat().st_size)
        if op == "imports":
            ensure(not b.session and not b.error, "Editoren er låst")
            z = self.root / "bundle.zip" if not p.get("backup") else backup_path(a, p["backup"])
            name, plan, files = unpack(read_file(z, MAX_BUNDLE+1048576), a.contracts)
            existing = sum(f.stat().st_size for f in self.root.iterdir()
                           if f.name not in files and f.name not in ("bundle.zip",".out"))
            ensure(existing + sum(map(len,files.values())) <= MAX_BUNDLE,
                   "For stor overføring. Lagre kladden og last siden på nytt.")
            (self.root / "bundle.zip").unlink(missing_ok=True)
            for n, raw in files.items():
                (self.root / n).write_bytes(raw)
            return dict(file=name, plan=plan)
        if op == "library":
            entries = []
            for sid in sorted(a.records, reverse=True):
                if a.records[sid] in ("unfinished","unclassified"):
                    continue
                try:
                    s = a.replay(sid)
                    entries.extend(dict(source="copy",sid=sid,name=n) for n in s["plan"].get("files",{}))
                    entries.extend(dict(source="upload",sid=sid,name=e["file"],caption=e["caption"])
                                   for e in s["events"] if e["kind"]=="upload")
                except ERRORS:
                    continue
            return dict(entries=entries, backups=[p.name for p in sorted(a.backups.glob("*.zip"), reverse=True)])
        if op in ("create","save"):
            ensure(not b.session and not b.error and not a.current.exists(), "Editoren er låst")
            reply = execute(b, now, op, p, self.attach(p["plan"], a, p))
            for n in p["plan"].get("files", {}):
                (self.root / n).unlink(missing_ok=True)
            return reply
        if op in ("delete","open","list","sample","copy","rename","restore","resolve","purge"):
            return execute(b, now, op, p, scratch=self.root)
        if op == "scan":
            if b.error:
                a.inspect()
                if not a.problem:
                    b.__init__(a.root, str(a.zone), now)
            b.scan(now)
        elif op == "repair":
            ensure(p.get("confirmed") is True, "Bekreft handlingen")
            a.recover(p["proposal"])
            b.__init__(a.root, str(a.zone), now)
        elif op == "undoSwap":
            old = p["name"]
            ensure(old in a.interrupted and old.startswith(".previous-") and not b.session, "Kontroller mappen")
            name = old[len(".previous-"):] + ".json"
            dest = a.folder(name)
            from .bundles import checked
            previous = directory(a.templates / old)
            checked(previous, name, a.contracts)
            ensure(not dest.exists() and not dest.is_symlink(), "Målmappen finnes. Behold begge og kontroller manuelt.")
            previous.rename(dest)
            sync(a.templates)
            b.scan(now)
        elif op in ("act", "observe"):
            current = view_data(b, now, False)
            ensure(p.get("key")==current["key"], "Status er endret. Kontroller fase og forsøk.")
            if op == "observe":
                media_name(p["name"])
                observation(b, now, p, read_file(self.root / p["name"]))
            else:
                key = p["action"]
                ensure(key in COMMANDS, "Ukjent handling")
                ensure(key not in ("start","template") or not drafts, "Lagre eller forkast kladd først")
                if key == "lagre_fasepunktkommentar":
                    b.field("fasepunkt_for_kommentar", p["target"], now)
                    b.field("fasepunktkommentar", p["text"], now)
                if key == "bekreft_fasepunkt":
                    ensure(p.get("manual") == current.get("manual"), "Neste bekreftelse er endret")
                b.run(now, key, p.get("value"))
        else:
            raise ValueError("Ukjent operasjon")
        b.project(now)
        return view_data(b, now)
