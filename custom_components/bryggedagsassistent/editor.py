"""Bindings for the original 15-slot HA editors. Preserve schema 1.0 on disk."""
import json

from .contracts import encode
from .plans import parse_v1
from .bundles import base_plan, decode, ensure

TYPES = dict(activity="Aktivitet", addition="Tilsetning", measurement="Måling",
             control="Kontroll", warning="Varsel")
EVENTS = dict(brew_start_actual="Bryggestart (faktisk)", brew_end_effective="Bryggeslutt (løpende)",
              brew_end_actual="Bryggeslutt (faktisk)", phase_start_planned="Fasestart (planlagt)",
              phase_start_actual="Fasestart (faktisk)", phase_end_effective="Faseslutt (løpende)",
              phase_end_actual="Faseslutt (faktisk)", phasepoint_due="Fasepunkt (plantid)",
              phasepoint_reached="Fasepunkt passert", phasepoint_confirmed="Fasepunkt bekreftet")
ENABLED = {True: "Aktiv", False: "Deaktivert"}
PHASE = {"navn": ("title", None), "varighet_min": ("duration_min", None),
         "status": ("enabled", ENABLED), "rekkefolge": ("order_id", None)}
POINT = {"aktiv": ("enabled", ENABLED), "type": ("type", TYPES), "navn": ("name", None),
         "beskrivelse": ("description", None), "forventet": ("expected_value", None),
         "tid_min": ("time.offset_min", None),
         "tid_ref": ("time.reference", dict(phase_start="Fasestart", phase_end="Faseslutt")),
         "bekreftelse": ("requires_confirmation", {True: "Ja", False: "Nei"})}
TIMER = {"status": ("enabled", ENABLED), "navn": ("text", None), "rekkefolge": ("order_id", None),
         "retning": ("mode", dict(count_up="Tell opp", count_down="Tell ned")),
         "pauseoppforsel": ("pause_behavior", {"continue": "Fortsett etter klokke",
                                                    "follow_pause": "Følg bryggepause"})}
SLOTS = range(1, 16)


def validate(contracts, raw):
    # The converter validates a separate copy. Never write its 2.1 output to a 1.0 file.
    ensure(len(raw) <= 5242880, "For stor template")
    data = decode(raw)
    cache = vars(contracts).setdefault("_valid_plans", {})
    if raw in cache:
        return data, list(cache[raw])
    try:
        converted = parse_v1(contracts, base_plan(data) if data.get("schema_version") == "2.0" else raw)
    except (KeyError, TypeError, AttributeError, IndexError) as exc:
        raise ValueError("Ugyldig template") from exc
    if not any(p["enabled"] for p in data["phases"]):
        raise ValueError("Minst én fase må være aktiv")
    warnings = [c["message"] for c in converted["changes"] if c["source"] == c["target"]
                and c["source"] not in ("schema_version",) and c["message"] != "Fase-ID"]
    if len(cache) >= 12:
        cache.pop(next(iter(cache)))
    cache[raw] = tuple(warnings)
    return data, warnings


def ordered(rows):
    return sorted(rows, key=lambda r: r["order_id"])


def option(row, title, default):
    return row["id"] + " – " + (row[title] or default) + ("" if row["enabled"] else " (deaktivert)")


def binding(row, path):
    if "." in path:
        group, path = path.split(".")
        row = row[group]
    return row, path


def slots(rows, default):
    lookup = {r["id"]: r for r in rows}
    return {f"{i:02}": lookup.get((d := default(i))["id"], d) for i in SLOTS}


def empty_timer(i):
    return dict(id=f"timer_{i:02}", enabled=False, order_id=i, text="", mode="count_down",
                pause_behavior="follow_pause",
                start=dict(event="brew_start_actual", ref_id="", offset_min=0),
                end=dict(event="brew_end_effective", ref_id="", offset_min=0))


class Editor:
    def __init__(self, plan):
        self.plan = plan
        self.phases = ordered(plan["phases"])
        self.selected = self.phases[0]["id"]
        self.timers = slots(plan["timers"], empty_timer)
        self.timer = ordered(self.timers.values())[0]["id"][6:]
        self.drafts = {}
        self.dirty = False

    def items(self):
        p = self.selected
        if p not in self.drafts:
            phase = next(row for row in self.phases if row["id"] == p)
            self.drafts[p] = slots(phase["items"], lambda i: dict(
                id=f"{p}_{i:02}", enabled=False, order_id=i, name="", description="",
                expected_value="", type="activity", requires_confirmation=False,
                time=dict(reference="phase_start", offset_min=0)))
        return self.drafts[p]

    def references(self, event):
        phases = [p for p in self.phases if p["enabled"]]
        if event.startswith("phase_"):
            return {p["id"]: p["id"] + " – " + p["title"] for p in phases}
        if event.startswith("phasepoint_"):
            return {i["id"]: i["id"] + " – " + i["name"] for p in phases for i in p["items"]
                    if i["enabled"] and (event != "phasepoint_confirmed" or i["requires_confirmation"])}
        return {"": "–"}

    def fields(self):
        yield "template_notat", self.plan, "note", None
        for p in self.phases:
            for key, (path, labels) in PHASE.items():
                yield f"fase_{p['id']}_{key}", p, path, labels
        for slot, item in self.items().items():
            for key, (path, labels) in POINT.items():
                yield f"punkt_{slot}_{key}", item, path, labels
        timer = self.timers[self.timer]
        for key, (path, labels) in TIMER.items():
            yield "timer_" + key, timer, path, labels
        for side, prefix in (("start", "timer_start_"), ("end", "timer_slutt_")):
            anchor = timer[side]
            yield prefix + "hendelse", anchor, "event", EVENTS
            yield prefix + "referanse", anchor, "ref_id", self.references(anchor["event"]) or {"": "–"}
            yield prefix + "offset_min", anchor, "offset_min", None

    def project(self, values, options):
        for key, rows, selected, field, fallback in (
                ("rediger_fase", self.phases, self.selected, "title", "Uten navn"),
                ("rediger_timer", ordered(self.timers.values()), "timer_" + self.timer, "text", "Uten tekst")):
            labels = {r["id"]: option(r, field, fallback) for r in rows}
            values[key], options[key] = labels[selected], list(labels.values())
        for key, row, path, labels in self.fields():
            obj, field = binding(row, path)
            v = obj[field]
            if labels and field == "ref_id":
                options[key] = list(labels.values())
            values[key] = labels.get(v, next(iter(labels.values()))) if labels else v

    def change(self, contracts, key, value):
        if key == "rediger_fase":
            self.selected = value[:2]
            return None
        if key == "rediger_timer":
            self.timer = value[6:8]
            return None
        row, path, labels = next((r, p, m) for k, r, p, m in self.fields() if key == k)
        obj, field = binding(row, path)
        if labels:
            value = {label: v for v, label in labels.items()}[value]
        if field in ("title", "text", "name"):
            value = value.strip()
        if key.startswith("punkt_"):
            obj[field] = value
            phase = next(p for p in self.phases if p["id"] == self.selected)
            phase["items"] = [i for i in self.items().values() if i["enabled"]]
        elif key.startswith("timer_"):
            timer = self.timers[self.timer]
            obj[field] = value
            if field == "event":
                refs = self.references(value)
                if not refs:
                    raise ValueError("Ingen gyldig referanse for hendelsen")
                if obj["ref_id"] not in refs:
                    obj["ref_id"] = next(iter(refs))
            timers = ordered(t for t in self.plan["timers"] if t["id"] != timer["id"])
            timers.insert(timer["order_id"] - 1, timer)
            self.plan["timers"] = timers
            for n, t in enumerate(timers, 1):
                t["order_id"] = n
        elif field == "order_id":
            self.phases.remove(row)
            self.phases.insert(value - 1, row)
            for n, p in enumerate(self.phases, 1):
                p["order_id"] = n
        else:
            obj[field] = value
        _, warnings = validate(contracts, encode(self.plan))
        self.dirty = True
        return warnings
