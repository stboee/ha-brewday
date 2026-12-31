"""Serialized operator actions for the native Lovelace dashboard. No HA imports."""
from copy import deepcopy
from hashlib import sha256
import json

from .archive import Archive, EMPTY, NONE, REPORT, files
from .contracts import Fault, ROOT, VERSION, encode
from .editor import Editor
from .template_library import prepared
from .timeline import NEXT, PREVIOUS, Timeline

COMMANDS = dict(start="START", pause="PAUSE", fortsett="RESUME", tilbake="PREVIOUS",
                neste_fase="CONFIRM_DONE", avslutt="END_BREWDAY", bekreft_fasepunkt="CONFIRM_EVENT",
                lagre_fasepunktkommentar="PHASE_NOTE", generer_rapport="REPORT",
                klargjor_ny_bryggedag="RESET", nodavslutt_ved_systemfeil="EMERGENCY_END",
                lagre_template="SAVE_TEMPLATE", forkast_templateendringer="LOAD_TEMPLATE",
                oppdater_templateliste="REFRESH_TEMPLATE_LIST", oppdater_systemkontroll="STORAGE_REFRESH",
                behold_siste_100_rapporter="CLEAN_REPORTS", generer_historisk_rapport="HISTORICAL_REPORT")
LABELS = dict(avslutt="Avslutt bryggedag", start="Start bryggedag", template="Last template", tilbake="Tilbake",
              template_notat="Oppdater templatenotat", behold_siste_100_rapporter="Rydd rapportarkiv",
              forkast_templateendringer="Last template")
ERRORS = (ValueError, KeyError, IndexError, TypeError, Fault, OSError)


def blank():
    return dict(phases=[], timers=[], note="", schema_version="1.0")


def need(condition, message):
    if not condition:
        raise ValueError(message)


class Brew:
    def __init__(self, root, zone, now):
        self.spec = json.loads((ROOT / "entities.json").read_bytes())
        self.archive = Archive(root, zone)
        self.presses = {}
        self.command, self.result, self.message, self.processed = None, "Ingen kommando", None, None
        self.history = EMPTY
        self.error = None
        self.clear()
        if self.archive.problem:
            self.error = self.archive.problem
        elif self.archive.current.exists():
            try:
                session = self.archive.read(self.archive.current)
                self.session, self.name = session, session["file"]
                self.digest, self.saved = session["digest"], session["saved"]
                self.editor = Editor(session["plan"])
                if now < session["last_ms"]:
                    self.archive.clock_warning = True
                    now = session["last_ms"]
                view = self.view(now)
                if view.active:
                    session["events"].append(view.record("state_restored", view.upcoming or view.previous,
                                                        elapsed=view.elapsed, status=view.status))
                    session["events"].extend(view.pending())
                    self.archive.persist(session)
                    self.receipt("Gjenopprett sesjon", now)
            except ERRORS as exc:
                self.error = f"Gjenoppretting feilet: {exc}"
        self.scan(now)
        self.project(now)

    def clear(self):
        self.name, self.digest, self.saved = NONE, "", None
        self.session = self.editor = None
        self.text, self.target, self.warnings = "", NEXT, []

    def view(self, now):
        if self.session:
            return Timeline(self.session["plan"], self.session["events"], now)
        return Timeline(self.editor.plan if self.editor else blank(), [], now)

    def scan(self, now):
        a = self.archive
        a.scan(now, self.session, self.name, self.digest)
        if a.problem:
            self.error = a.problem
        if self.history not in a.history:
            self.history = a.history[0]

    def receipt(self, label, now, result="Utført", message=None):
        self.command, self.processed = label, self.archive.local(now)
        self.result, self.message = result, message

    def project(self, now, *, clock_only=False):
        a = self.archive
        view = self.view(now)
        self.active = view.active and not self.error
        if clock_only:
            v, attrs, options = self.values.copy(), self.attrs.copy(), self.options
        else:
            options = {k: d["options"] for k, d in self.spec.items() if "options" in d}
            v = {k: d["options"][0] if "options" in d else d.get("min_value", "") for k, d in self.spec.items()}
            attrs = dict(a.attrs)
            v.update(a.values)
            v.update(template=self.name, aktiv_template=self.name, fasepunktkommentar=self.text,
                     historisk_sesjon=self.history, fasepunkt_for_kommentar=self.target,
                     kommandoresultat=self.result)
            options.update(template=a.options if self.name in a.options else a.options + [self.name],
                           historisk_sesjon=a.history, fasepunkt_for_kommentar=[NEXT, PREVIOUS] +
                           [i["id"] + " – " + i["name"] for i in view.items])
            attrs["status"] = dict(flow_version=VERSION, expected_dashboard_version="2026.11.07-1",
                                   session_schema_version="1.0", event_schema_version="1.0")
            attrs["kommandoresultat"] = dict(command=self.command, processed_at=self.processed, message=self.message)
            attrs["aktiv_template"] = dict(status="Gyldig" if self.editor else NONE,
                dirty=bool(self.editor and self.editor.dirty), saved_at=a.local(self.saved) if self.saved else None,
                validation_errors=[], validation_warnings=self.warnings)
            if self.editor:
                self.editor.project(v, options)
            messages = [dict(severity="Advarsel", source="Template", message=m) for m in a.invalid]
            if self.error or self.message:
                messages.append(dict(severity="Feil" if self.error else "Advarsel", source="Bryggedag",
                                     message=self.error or self.message))
            attrs["driftsmeldinger"] = dict(messages=messages)
            v["driftsmeldinger"] = str(len(messages))
        view.project(v, attrs, a.local)
        if self.error:
            v["status"] = "error"
        self.values, self.attrs, self.options = v, attrs, options
        return v, attrs, options

    def load(self, filename):
        need(not self.session, "Templatebytte er sperret mens bryggedagen er aktiv")
        if filename == NONE:
            self.clear()
            return
        plan, warnings, digest, saved = self.archive.read_template(filename)
        self.name, self.digest, self.saved, self.warnings = filename, digest, saved, warnings
        self.editor = Editor(plan)

    def field(self, key, value, now):
        config, a = self.spec[key], self.archive
        if config["platform"] == "select":
            need(value in self.options[key], "Valget finnes ikke lenger")
        elif config["platform"] == "number":
            need(type(value) in (int, float) and int(value) == value
                 and config["min_value"] <= value <= config["max_value"], "Ugyldig tall")
            value = int(value)
        else:
            need(isinstance(value, str) and len(value) <= config["max_length"], "Ugyldig tekstlengde")
        if key == "template":
            need(not self.editor or not self.editor.dirty, "Lagre eller forkast endringene før templatebytte")
            self.load(value)
            self.scan(now)
        elif key == "historisk_sesjon":
            self.history = value
        elif key in ("fasepunkt_for_kommentar", "fasepunktkommentar"):
            need(self.active, "Fasepunktkommentar krever aktiv brygging")
            if key == "fasepunktkommentar":
                self.text = value
            else:
                self.target = value
        else:
            need(not self.session and self.editor, "Velg en template mellom brygg")
            candidate = deepcopy(self.editor)
            warnings = candidate.change(a.contracts, key, value)
            if warnings is not None:
                self.warnings = warnings
            self.editor = candidate

    def begin(self, now):
        a = self.archive
        need(not self.session and not a.current.exists(), "Start er bare tilgjengelig når status er idle")
        self.scan(now)
        a.verify(self.name, self.digest)
        need(a.ready, "Bryggestart er sperret av systemkontrollen")
        need(not self.editor.dirty, "Lagre eller forkast ulagrede endringer før start")
        # Always start from the validated, saved revision, including older unedited templates.
        self.load(self.name)
        sid = a.stamp(now) + "-" + self.name[:-5]
        need(not (a.sessions / sid).exists(), "Sesjonsnavnet er i bruk. Prøv igjen neste sekund.")
        need(len((a.stamp(now)+"-"+sid+"-historisk-rapport.html").encode()) <= 255, "For langt navn")
        plan = self.editor.plan
        return dict(schema=2, id=sid, file=self.name, saved=self.saved, digest=self.digest, plan=plan,
                    plan_sha256=sha256(encode(plan)).hexdigest(), events=[], outcome="active")

    def action(self, key, value, now, command):
        a, view = self.archive, self.view(now)
        if self.error:
            need(key in ("nodavslutt_ved_systemfeil", "oppdater_systemkontroll"), self.error)
        if key not in COMMANDS:
            self.field(key, value, now)
            return
        if key == "oppdater_templateliste":
            a.catalog()
        elif key == "lagre_template":
            need(not self.session and self.editor, "Velg en template mellom brygg")
            plan = prepared(a.contracts, self.editor.plan)
            self.digest, self.saved = a.save(self.name, self.digest, plan, now)
            self.load(self.name)
        elif key == "forkast_templateendringer":
            self.load(self.name)
        elif key == "behold_siste_100_rapporter":
            for path in a.report_files()[100:]:
                path.unlink()
        elif key == "generer_historisk_rapport":
            need(not view.active and self.history in a.history and self.history != EMPTY, "Velg en historisk sesjon")
            path = a.current if self.session and self.history == self.session["id"] else a.path(self.history)
            a.report(a.read(path), now, True)
        elif key != "oppdater_systemkontroll":
            self.button(key, view, now, command)
            if key in ("pause", "fortsett", "bekreft_fasepunkt", "lagre_fasepunktkommentar"):
                return
        self.scan(now)

    def button(self, key, view, now, command):
        a = self.archive
        if key == "nodavslutt_ved_systemfeil" and self.error:
            a.inspect()
            need(a.repair and a.repair["kind"] == "emergency", "Velg en trygg handling i Systemkontroll")
            a.recover(a.repair)
            self.error = None
            self.clear()
            return
        session = self.begin(now) if key == "start" else deepcopy(self.session)
        need(session, "Ingen pågående bryggedag")
        events = session["events"]
        events.append(view.record("button", view.upcoming, command=COMMANDS[key], label=command, result="Utført"))
        if key == "start":
            events.insert(0, view.record("started"))
            events.append(dict(kind="phase_started", phase=view.phases[0]["id"], attempt=1, at=now))
        elif key in ("neste_fase", "tilbake"):
            need(view.active, "Ingen aktiv fase")
            n = view.index + (1 if key == "neste_fase" else -1)
            need(n >= 0, "Tilbake krever en aktiv fase etter første fase")
            events.extend(view.pending(skip=True))
            events.append(view.record("phase_closed"))
            if n == len(view.phases):
                events.append(view.record("completed"))
                session["outcome"] = "completed"
            else:
                p = view.phases[n]
                if key == "tilbake":
                    events.append(view.record("previous", description=view.phase["title"] + " → " +
                                              p["title"] + " (startet på nytt)"))
                attempt = 1 + sum(v["phase"] == p for v in view.attempts)
                events.append(dict(kind="phase_started", phase=p["id"], attempt=attempt, at=now))
        elif key == "pause":
            need(view.active and not view.paused, "Pause krever aktiv brygging")
            events.append(view.record("paused"))
        elif key == "fortsett":
            need(view.active and view.paused, "Bryggedagen står ikke på pause")
            events.append(view.record("resumed"))
        elif key == "bekreft_fasepunkt":
            need(view.manual, "Ingen bekreftelsespunkt er tilgjengelig")
            events.append(view.record("confirmed", view.manual))
        elif key == "lagre_fasepunktkommentar":
            need(self.text.strip(), "Kommentarfeltet er tomt")
            selected = view.previous if self.target == PREVIOUS else next(
                (i for i in view.items if i["id"] == self.target[:5]), None)
            item = selected or view.upcoming
            need(item, "Valgt fasepunkt finnes ikke i aktiv fase")
            events.append(view.record("note", item, text=self.text.strip(), target=self.target))
        elif key == "avslutt":
            need(view.active, "Avslutt krever aktiv brygging")
            events.extend([view.record("phase_closed"), view.record("ended")])
            session["outcome"] = "ended"
        elif key == "generer_rapport":
            events.append(view.record("report"))
            filename = a.report(session, now)
            events.append(view.record("generated", text=filename))
        elif key in ("klargjor_ny_bryggedag", "nodavslutt_ved_systemfeil"):
            emergency = key == "nodavslutt_ved_systemfeil"
            need(self.error if emergency else view.end, "Klargjøring er sperret under aktiv brygging")
            if emergency:
                session["outcome"] = "unfinished"
            if not emergency:
                events.append(view.record("generated", text=a.report(session, now)))
            events.append(view.record("emergency" if emergency else "reset"))
            a.finish(session)
            self.clear()
            self.error = None
            return
        else:
            raise ValueError("Ukjent knapp")
        updated = Timeline(session["plan"], events, now)
        events.extend(updated.pending())
        a.persist(session)
        self.session = session
        if key in ("start", "neste_fase", "tilbake", "avslutt"):
            self.target = NEXT

    def rejected(self, now, key, label, result, message=None):
        self.receipt(label, now, result, message)
        if not self.session or self.error or key not in COMMANDS:
            return
        view = self.view(now)
        candidate = deepcopy(self.session)
        candidate["events"].append(view.record("button", view.upcoming, command=COMMANDS[key],
                                               label=label, result=result))
        if message:
            candidate["events"].append(view.record("blocked", text=message))
        try:
            self.archive.persist(candidate)
        except OSError as exc:
            self.error = str(exc)
            self.receipt(label, now, "Feilet", str(exc))
        else:
            self.session = candidate

    def run(self, now, key=None, value=None):
        if self.session and now < self.session.get("last_ms", 0):
            self.archive.clock_warning = True
            now = self.session["last_ms"]
        if key is None:
            if self.active:
                rows = list(self.view(now).pending())
                if rows:
                    candidate = deepcopy(self.session)
                    candidate["events"].extend(rows)
                    try:
                        self.archive.persist(candidate)
                        self.session = candidate
                    except OSError as exc:
                        self.error = f"Kunne ikke lagre journalen: {exc}"
            return self.project(now, clock_only=not self.error)
        label = LABELS.get(key, self.spec[key]["name"])
        for prefix, title in (("fase_", "Oppdater fase"), ("punkt_", "Oppdater fasepunkter"),
                              ("timer_", "Oppdater timer")):
            if key.startswith(prefix):
                label = title
        if key in COMMANDS and 0 <= now - self.presses.get(key, now - 2000) < 2000:
            self.rejected(now, key, label, "Ignorert dobbelttrykk")
            return self.project(now)
        try:
            self.action(key, value, now, label)
            if key in COMMANDS:
                self.presses[key] = now
            if key not in ("fasepunkt_for_kommentar", "fasepunktkommentar", "historisk_sesjon"):
                self.receipt(label, now)
        except (ValueError, Fault) as exc:
            self.rejected(now, key, label, "Sperret", str(exc))
        except OSError as exc:
            self.error = str(exc)
            self.receipt(label, now, "Feilet", str(exc))
        result = self.project(now)
        if self.active and key in ("start", "neste_fase", "tilbake") and self.result == "Utført":
            # Node-RED sets running on entry. Only the following TICK tests due points.
            self.values["status"] = "running"
        return result
