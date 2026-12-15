"""Strict legacy import, AP4b model validation and stable processing order."""
import json
import re

from .contracts import Fault, require, encode


def due_offset(phase, item):
    base = phase["duration_min"] if item["reference"] == "phase_end" else 0
    return 60_000 * (base + item["offset_min"])


def ordered(rows):
    return sorted((p for p in rows if p["enabled"]), key=lambda p: p["order_id"])


def points(phase):
    return sorted((i for i in phase["items"] if i["enabled"]),
                  key=lambda i: (due_offset(phase, i), i["priority"]))


def unique(rows, field, path):
    result = {r[field]: r for r in rows}
    require(len(result) == len(rows), "Duplisert nummer.", path + "." + field)
    return result


def validate(contracts, plan):
    contracts.validate("Template", plan)
    require(len(encode(plan)) <= contracts.spec["max_json_bytes"], "Plan over 5 MiB.", code="limit")
    phases = unique(plan["phases"], "id", "phases")
    require(len(phases) + len(plan["timers"]) + sum(len(p["items"]) for p in phases.values())
            <= 10000, "Maks 10 000 rader.", code="limit")
    require(not plan["attachments"], "Vedlegg er ikke aktivert i P1.")
    notes = []
    for group, name in (("phases", "title"), ("timers", "text")):
        rows = plan[group]
        unique(rows, "id", group)
        order = unique(rows, "order_id", group)
        require(set(order) == set(range(1, len(rows) + 1)), "Bruk fortløpende rekkefølge.", group)
        names = [r[name].strip().casefold() for r in rows if r[name].strip()]
        if len(names) != len(set(names)):
            notes.append((group, "Like navn – numrene skiller radene."))
    index = {}
    for phase in phases.values():
        path = f"fase {phase['id']}"
        require(not phase["attachments"], "Vedlegg støttes ikke i P1.", path)
        index[phase["id"]] = unique(phase["items"], "id", path)
        seen = set()
        for item in phase["items"]:
            where = f"{path}, punkt {item['id']}"
            require(not item["attachments"], "Vedlegg støttes ikke i P1.", where)
            if not item["enabled"]:
                continue
            offset = due_offset(phase, item)
            priority = (offset, item["priority"])
            require(priority not in seen, "Samme forfall og prioritet.", where)
            seen.add(priority)
            if not 0 <= offset <= phase["duration_min"] * 60000:
                notes.append((where, "Forfall utenfor fase – tidspunktet er beholdt."))
    for timer in plan["timers"]:
        for side in ("start", "end"):
            a = timer[side]
            loc = f"timer {timer['id']}.{side}"
            if a["phase_id"] is None:
                continue
            phase = phases.get(a["phase_id"])
            require(phase and (phase["enabled"] or not timer["enabled"]), "Ugyldig fasereferanse.", loc)
            if a["point_id"] is not None:
                item = index[phase["id"]].get(a["point_id"])
                require(item and (item["enabled"] or not timer["enabled"]), "Ugyldig punktreferanse.", loc)
                if timer["enabled"] and a["event"] == "phasepoint_confirmed":
                    require(item["requires_confirmation"], "Punktet bekreftes ikke.", loc)
    return notes


def parse_v1(contracts, raw):
    require(isinstance(raw, bytes) and len(raw) <= contracts.spec["max_json_bytes"],
            "Velg én JSON-fil på maks 5 MiB.", code="limit")

    def pairs(items):
        require(len(dict(items)) == len(items), "Duplisert JSON-felt.")
        return dict(items)

    try:
        data = json.loads(raw.decode("utf8"), object_pairs_hook=pairs)
        encode(data)  # Also reject non-finite numbers and lone UTF-16 surrogates.
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise Fault("invalid", "Filen må inneholde ett gyldig UTF-8 JSON-dokument.") from exc
    fields(data, "schema_version note phases timers", "$")
    require(data["schema_version"] == "1.0", "Forventet schema 1.0.", "schema_version", "version")
    text(data["note"], 255, "note")
    phases, timers = data["phases"], data["timers"]
    require(type(phases) is list and len(phases) == 15, "Forventet 15 faser.", "phases")
    require(type(timers) is list and len(timers) <= 15, "Forventet 0–15 timere.", "timers")
    changes = []

    def trace(source, target, message):
        changes.append(dict(source=source, target=target, message=message))

    trace("schema_version", "schema_version", "1.0 → 2.1")
    for i, phase in enumerate(phases):
        path = f"phases[{i}]"
        fields(phase, "id order_id enabled title duration_min items", path)
        old = phase["id"]
        phase["id"] = number(old, path)
        phase["attachments"] = []
        text(phase["title"], 120, path + ".title")
        rows = phase["items"]
        require(type(rows) is list and len(rows) <= 15, "Forventet 0–15 punkter.", path)
        trace(old, str(phase["id"]), "Fase-ID")
        ranks = set()
        for j, item in enumerate(rows):
            point = f"{path}.items[{j}]"
            fields(item, "id order_id enabled type name description expected_value time requires_confirmation", point)
            fields(item["time"], "reference offset_min", point + ".time")
            for key in ("name", "description", "expected_value"):
                text(item[key], 255, point + "." + key)
            key = item["id"]
            require(type(key) is str and key.startswith(old + "_"), "Feil faseprefiks.", point)
            item["id"] = number(key[3:], point)
            order = rank(item.pop("order_id"), point)
            require(order not in ranks, "Duplisert punktrekkefølge.", point)
            ranks.add(order)
            item.update(priority=order, attachments=[], **item.pop("time"))
            trace(key, f"{phase['id']}.{item['id']}", f"order_id → priority {order}; time → reference og offset_min")
    for i, timer in enumerate(timers):
        path = f"timers[{i}]"
        fields(timer, "id order_id enabled text mode pause_behavior start end", path)
        old = timer["id"]
        require(type(old) is str and old.startswith("timer_"), "Feil timer-ID.", path)
        timer["id"] = number(old[6:], path)
        text(timer["text"], 120, path + ".text")
        rank(timer["order_id"], path)
        for side in ("start", "end"):
            a = timer[side]
            fields(a, "event ref_id offset_min", path + "." + side)
            ref = a.pop("ref_id")
            require(type(ref) is str, "Ugyldig referanse.", path)
            parts = ref.split("_") if ref else []
            require(len(parts) <= 2, "Ugyldig referanse.", path)
            a["phase_id"] = number(parts[0], path) if parts else None
            a["point_id"] = number(parts[1], path) if len(parts) == 2 else None
            trace(f"{old}.{side}.ref_id={ref}", f"{timer['id']}.{side}", "Fase og punkt separert.")
    unique(timers, "order_id", "timers")
    for i, timer in enumerate(sorted(timers, key=lambda t: t["order_id"]), 1):
        trace(f"timer_{timer['id']:02}", str(timer["id"]), f"order_id {timer['order_id']} → {i}")
        timer["order_id"] = i
    data.update(attachments=[], schema_version="2.1")
    for path, warning in validate(contracts, data):
        trace(path, path, warning)
    return contracts.validate("Importutkast", dict(candidate=data, changes=changes))


def fields(obj, keys, path):
    require(type(obj) is dict and set(obj) == set(keys.split()), "Ukjent eller manglende felt.", path)


def text(value, limit, path):
    require(type(value) is str and len(value) <= limit, f"Forventet tekst, maks {limit} tegn.", path)


def number(value, path):
    require(type(value) is str and re.fullmatch("0[1-9]|1[0-5]", value), "Forventet ID 01–15.", path)
    return int(value)


def rank(value, path):
    require(type(value) is int and 1 <= value <= 15, "Forventet heltall 1–15.", path)
    return value
