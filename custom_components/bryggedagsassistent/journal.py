"""One fsynced JSONL operation per change. Only the pointer selects the current brew."""
from collections import Counter
import os
from pathlib import Path
import shutil
from tempfile import mkdtemp

from .bundles import SID, atomic, check_media, checked, decode, directory, ensure, media, media_name, read_file, sha, space, sync
from .contracts import Fault, encode
from .timeline import phases

ERRORS = (ValueError, TypeError, KeyError, IndexError, OSError, Fault, OverflowError, AttributeError, RecursionError)
KINDS = set("started button phase_started phase_closed paused resumed note reached confirmed deviation "
            "previous completed ended reset emergency blocked state_restored report generated upload".split())


class Replay:
    def __init__(self, plan):
        self.ids = [p["id"] for p in phases(plan)]
        self.items = {i["id"]: i for p in phases(plan) for i in p["items"] if i["enabled"]}
        self.counts = Counter()
        self.active = self.outcome = None
        self.paused = self.closed = False
        self.pos = -1
        self.done = set()

    def apply(self, e):
        k = e["kind"]
        ensure(k in KINDS and not self.closed and type(e["at"]) is int and
               0 <= e["at"] < 253402000000000, "Ugyldig hendelse")
        if k == "started":
            ensure(not self.outcome, "Ekstra start")
            self.outcome = "active"
        elif k == "phase_started":
            pid = e["phase"]
            n = self.ids.index(pid)
            self.counts[pid] += 1
            ensure(self.outcome == "active" and not self.active and abs(n-self.pos) == 1
                   and self.counts[pid] == e["attempt"], "Ugyldig faseforsøk")
            self.pos, self.active, self.done = n, pid, set()
        elif k == "phase_closed":
            ensure(self.active and self.active == e["phase"], "Feil faseslutt")
            self.active, self.paused = None, False
        elif k in ("completed", "ended"):
            ensure(not self.active and self.outcome == "active" and
                   (k == "ended" or self.pos == len(self.ids)-1), "Ugyldig avslutning")
            self.outcome = k
        elif k in ("reset", "emergency"):
            ensure(k == "emergency" or self.outcome in ("ended", "completed"), "Åpent brygg")
            self.closed = True
            if k == "emergency":
                self.outcome = "unfinished"
        elif k in ("paused", "resumed"):
            ensure(self.active and self.paused == (k == "resumed"), "Ugyldig pause")
            self.paused = not self.paused
        elif k in ("note", "reached", "confirmed", "deviation", "upload"):
            ensure(self.active and (e.get("phase") in (None, self.active)), "Feil fase")
            if k != "upload" or e["scope"] != "session":
                ensure(e["phase"] == self.active and e["attempt"] == self.counts[self.active], "Feil forsøk")
            if k != "upload" or e["scope"] == "point":
                pid = e["point"]
                item = self.items[pid]
                ensure(pid.startswith(self.active + "_"), "Feil fasepunkt")
                if k in ("reached", "confirmed", "deviation"):
                    ensure(pid not in self.done and (k == "deviation" or
                           item["requires_confirmation"] == (k == "confirmed")), "Feil bekreftelse")
                    self.done.add(pid)
            if k == "upload":
                media_name(e["file"])
                ensure(isinstance(e["caption"], str) and isinstance(e["sha256"], str)
                       and len(e["sha256"]) == 64 and all(n in "0123456789abcdef" for n in e["sha256"]),
                       "Feil vedleggspost")
                ensure(e["scope"] in ("session","phase","point"), "Ukjent tilknytning")
            if k == "note":
                ensure(isinstance(e["text"], str) and isinstance(e["name"], str), "Ugyldig kommentar")


def revision(p):
    v = p.stat()
    return (v.st_dev, v.st_ino, v.st_size, v.st_mtime_ns)


class Journal:
    def directory_for(self, sid):
        ensure(SID.fullmatch(sid), "Ugyldig sesjonsnavn")
        return directory(directory(self.sessions) / sid)

    def path(self, sid):
        return self.directory_for(sid) / (sid + ".jsonl")

    def pointer(self):
        if not self.current.exists() and not self.current.is_symlink():
            return None
        data = decode(read_file(self.current, 1024))
        ensure(type(data) is dict and list(data) == ["active_session"]
               and isinstance(data["active_session"], str) and SID.fullmatch(data["active_session"]),
               "Ugyldig sesjonspeker")
        return data["active_session"]

    def replay(self, sid, *, tail=False):
        path = self.path(sid)
        ensure(not path.is_symlink() and path.is_file(), "Mangler sesjonsjournal")
        mark = revision(path)
        events, seq, last = [], 0, 0
        with path.open("rb") as stream:
            for line in stream:
                if not line.endswith(b"\n"):
                    ensure(seq and tail, "Ufullstendig siste linje")
                    break
                op = decode(line)
                seq += 1
                digest = op.pop("sha256")
                ensure(set(op) == {"version","session","seq","at_ms","events"} and op["version"] == 2
                       and op["session"] == sid and op["seq"] == seq and sha(encode(op)) == digest
                       and type(op["events"]) is list and op["events"] and type(op["at_ms"]) is int
                       and type(op["seq"]) is int and type(op["version"]) is int
                       and last <= op["at_ms"] < 253402000000000,
                       f"Ugyldig journalpost {seq}")
                last = op["at_ms"]
                if seq == 1:
                    start = op["events"][0]
                    name = sid[20:] + ".json"
                    ensure(start["kind"] == "started" and start["file"] == name, "Mangler startpost")
                    plan, _, checksum, saved = checked(path.parent / name[:-5], name, self.contracts)
                    ensure(start["digest"] == checksum, "Endret sesjonskopi")
                    state = Replay(plan)
                for event in op["events"]:
                    if event["kind"] == "upload":
                        event.update(at=op["at_ms"])
                    ensure(event["at"] == last, "Avvik i hendelsestid")
                    state.apply(event)
                    events.append(event)
                ensure(state.active or state.outcome != "active", "Avbrutt faseovergang")
        ensure(seq > 0 and mark == revision(path), "Tom eller endret journal")
        return dict(id=sid, schema=2, file=name, plan=plan, digest=checksum, saved=saved,
                    events=events, outcome=state.outcome, closed=state.closed, seq=seq, mark=mark,
                    persisted=len(events), last_ms=op["at_ms"], plan_sha256=sha(encode(plan)))

    def read(self, path):
        return self.replay(self.pointer() if path == self.current else path.stem)

    def persist(self, s):
        sid, seq = s["id"], s.get("seq", 0)
        rows = s["events"][s.get("persisted", 0):]
        ensure(rows, "Mangler hendelser")
        if not seq:
            rows[0].update(file=s["file"], digest=s["digest"])
        record = dict(version=2, session=sid, seq=seq+1, at_ms=rows[-1]["at"],
                      events=[{k:v for k,v in e.items() if k != "at"} if e["kind"] == "upload" else e for e in rows])
        line = encode(dict(record, sha256=sha(encode(record)))) + b"\n"
        if not seq:
            dest = self.sessions / sid
            ensure(not dest.exists() and not dest.is_symlink() and not self.pointer(), "Sesjonsnavnet er opptatt")
            source = self.verify(s["file"], s["digest"]).parent
            space(self.sessions, sum(p.stat().st_size for p in source.iterdir()))
            tmp = Path(mkdtemp(dir=self.sessions, prefix=".new-"))
            try:
                for name in ("uploads", "reports", source.name):
                    directory(tmp / name, True)
                for file in source.iterdir():
                    atomic(tmp / source.name / file.name, read_file(file))
                ensure(checked(tmp / source.name, s["file"], self.contracts)[2] == s["digest"],
                       "Endret template ved start")
                atomic(tmp / (sid + ".jsonl"), line)
                tmp.rename(dest)
                sync(self.sessions)
                atomic(self.current, encode(dict(active_session=sid)), replace=False)
            finally:
                if tmp.exists():
                    shutil.rmtree(tmp)
        else:
            path = self.path(sid)
            if self.pointer() != sid or path.is_symlink() or revision(path) != s["mark"]:
                raise OSError("Peker eller journal er endret. Kjør Systemkontroll.")
            with path.open("ab", buffering=0) as f:
                if f.write(line) != len(line):
                    raise OSError("Ufullstendig lagring")
                os.fsync(f.fileno())
        s.update(seq=seq+1, persisted=len(s["events"]), mark=revision(self.path(sid)), last_ms=record["at_ms"])

    def finish(self, session):
        self.persist(session)
        self.current.unlink()
        sync(self.state)

    def inspect(self):
        """Return facts and one unambiguous proposed action. Never choose the newest by date."""
        self.problem, self.repair, self.records, self.orphans = "", None, {}, []
        try:
            pointer = self.pointer()
            folders = list(directory(self.sessions).iterdir())
        except ERRORS as exc:
            self.problem = str(exc)
            return
        opened, damaged = [], []
        for p in folders:
            sid = p.name
            if not SID.fullmatch(sid):
                self.orphans.append(sid)
                continue
            try:
                self.directory_for(sid)
                marker = p / "unfinished.json"
                if marker.exists() and decode(read_file(marker, 2048)) == {"unfinished": sid}:
                    self.records[sid] = "unfinished"
                    continue
                session = self.replay(sid)
                self.records[sid] = session["outcome"]
                if not session["closed"]:
                    opened.append(sid)
                expected = {e["file"]:e["sha256"] for e in session["events"] if e["kind"] == "upload"}
                folder = directory(p / "uploads")
                actual = {f.name for f in folder.iterdir()}
                self.orphans.extend(f"{sid}/uploads/{n}" for n in expected.keys() ^ actual)
                for n in expected.keys() & actual:
                    try:
                        check_media(folder / n, expected[n], self.contracts)
                    except (OSError, ValueError):
                        self.orphans.append(f"{sid}/uploads/{n} (kontroll feilet)")
            except ERRORS as exc:
                self.records[sid] = "unclassified"
                damaged.append((sid, str(exc)))
        def offer(kind, sid, text):
            self.problem = text + " · " + sid
            self.repair = dict(kind=kind, sid=sid, token=sha(encode([kind, sid, revision(self.path(sid))])))
        if damaged:
            sid, msg = damaged[0]
            self.problem = "Kontroller " + " · ".join(f"{s}: {m}" for s,m in damaged)
            if len(damaged) == 1 and not opened and pointer in (None, sid):
                try:
                    if msg == "Ufullstendig siste linje":
                        good = self.replay(sid, tail=True)
                        offer("tail", sid, f"Bevar originalen og fjern ufullstendig slutt etter post {good['seq']}")
                    else:
                        offer("emergency", sid, "Ingen trygg reparasjon. Merk ufullført og bevar rådata. " + msg)
                except ERRORS:
                    pass
        elif pointer and pointer not in self.records:
            self.problem = "Mangler sesjonsmappe for " + pointer
        elif not pointer and len(opened) == 1:
            item = self.replay(opened[0])
            offer("pointer", opened[0], f"Gjenopprett pekeren. Siste post {item['seq']} · {self.local(item['last_ms'])}")
        elif len(opened) > 1 or (opened and opened[0] != pointer):
            self.problem = "Flere mulige sesjoner. Undersøk " + ", ".join(opened)
        elif pointer and not opened:
            if self.records[pointer]=="unfinished":
                offer("clear", pointer, "Nødavslutning lagret. Fjern gjenværende peker")
                return
            item = self.replay(pointer)
            generated = next((e["text"] for e in reversed(item["events"]) if e["kind"]=="generated"), None)
            if item["closed"] and generated and any(p.name == generated and p.is_file()
                    and not p.is_symlink() and p.stat().st_size for p in self.reports_for(pointer).glob("*-brewday-report.html")):
                offer("clear", pointer, "Fjern peker etter bekreftet sluttpost og rapport")
            else:
                self.problem = "Mangler sluttrapport for " + pointer

    def recover(self, proposal):
        self.inspect()
        ensure(self.repair and proposal == self.repair, "Grunnlaget er endret. Kjør kontroll på nytt.")
        sid, kind = proposal["sid"], proposal["kind"]
        path = self.path(sid)
        if kind == "tail":
            raw = path.read_bytes()
            atomic(path.with_suffix(".original-" + sha(raw)[:12]), raw, replace=False)
            atomic(path, raw[:raw.rindex(b"\n")+1])
            self.replay(sid)
        elif kind == "pointer":
            atomic(self.current, encode({"active_session": sid}), replace=False)
        elif kind == "emergency":
            atomic(path.parent / "unfinished.json", encode({"unfinished":sid}), replace=False)
        if kind in ("clear","emergency") and self.pointer() == sid:
            self.current.unlink()
            sync(self.state)
        self.inspect()
