"""Projection of schema 1.0 session events. All instants and offsets use milliseconds."""
from math import ceil

from .editor import TYPES, ordered

MIN = 60000
NEXT = "Neste aktuelle fasepunkt"
PREVIOUS = "Forrige aktuelle fasepunkt"


def duration(ms):
    h, rest = divmod(abs(ms) // 1000, 3600)
    m, s = divmod(rest, 60)
    return ("-" if ms < 0 else "") + (f"{h}t {m:02}m" if h else f"{m}:{s:02}")


def offset(phase, item):
    timing = item["time"]
    base = phase["duration_min"] if timing["reference"] == "phase_end" else 0
    return (base + timing["offset_min"]) * MIN


def points(phase):
    return sorted((i for i in phase["items"] if i["enabled"]),
                  key=lambda i: (offset(phase, i), i["order_id"]))


def phases(plan):
    return ordered(p for p in plan["phases"] if p["enabled"])


def pause_between(pauses, start, end):
    return sum(max(0, min(end, b or end) - max(start, a)) for a, b in pauses)


class Timeline:
    """Rebuild attempts, pauses and point results from the durable journal."""
    def __init__(self, plan, events, now):
        self.now, self.plan = now, plan
        self.phases = phases(plan)
        self.by_id = {p["id"]: p for p in self.phases}
        self.attempts, self.pauses, self.results = [], [], {}
        self.start = self.end = self.note = self.phase = None
        self.status = "idle"
        for e in events:
            kind, at = e["kind"], e["at"]
            if kind == "started":
                self.start = at
            elif kind == "phase_started":
                self.phase = self.by_id[e["phase"]]
                self.attempts.append(dict(phase=self.phase, start=at, end=None))
                self.results[self.phase["id"]] = {}
            elif kind == "paused":
                self.pauses.append([at, None])
            elif kind == "resumed":
                self.pauses[-1][1] = at
            elif kind == "phase_closed":
                if self.pauses and self.pauses[-1][1] is None:
                    self.pauses[-1][1] = at
                self.attempts[-1]["end"] = at
                self.phase = None
            elif kind in ("confirmed", "reached", "deviation"):
                self.results[e["phase"]][e["point"]] = e
            elif kind == "note":
                self.note = e
            elif kind in ("completed", "ended"):
                self.end, self.status = at, kind
        self.active = self.phase is not None
        self.items = points(self.phase) if self.active else []
        self.done, self.due = {}, {}
        self.index, self.elapsed = -1, 0
        self.upcoming = self.previous = self.manual = None
        self.remaining = sum(p["duration_min"] * MIN for p in self.phases) if not self.end else 0
        if not self.active:
            return
        self.index = self.phases.index(self.phase)
        self.done = self.results[self.phase["id"]]
        self.paused = bool(self.pauses and self.pauses[-1][1] is None)
        start = self.attempts[-1]["start"]
        base = start + pause_between(self.pauses, start, now)
        self.elapsed = max(0, now - base)
        self.phase_end = base + self.phase["duration_min"] * MIN
        self.remaining = max(0, self.phase_end - now) + sum(
            p["duration_min"] * MIN for p in self.phases[self.index + 1:])
        for i in self.items:
            key = i["id"]
            self.due[key] = due = base + offset(self.phase, i)
            if key in self.done or due <= now:
                self.previous = i
            if key in self.done:
                continue
            if i["requires_confirmation"]:
                self.manual = self.manual or i
            if i["requires_confirmation"] or due > now:
                self.upcoming = self.upcoming or i
        if self.paused:
            self.status = "paused"
        elif self.manual and self.due[self.manual["id"]] <= now:
            self.status = "waiting_event"
        elif now >= self.phase_end:
            self.status = "waiting_confirmation"
        else:
            self.status = "running"

    def record(self, kind, item=None, **extra):
        phase = self.phase["id"] if self.active else None
        attempt = sum(a["phase"]["id"] == phase for a in self.attempts)
        e = dict(kind=kind, at=self.now, phase=phase, attempt=attempt, **extra)
        if item:
            e.update(point=item["id"], name=item["name"], delta=self.now - self.due[item["id"]])
        return e

    def pending(self, skip=False):
        for item in self.items:
            key = item["id"]
            if key in self.done:
                continue
            if not self.paused and not item["requires_confirmation"] and self.due[key] <= self.now:
                yield self.record("reached", item)
            elif skip:
                yield self.record("deviation", item)

    def time_map(self):
        previous = {a["phase"]["id"]: a for a in self.attempts}
        times, future, cursor = {}, False, self.start or self.now
        for p in self.phases:
            key = p["id"]
            attempt = previous.get(key) if not future else None
            start = attempt["start"] if attempt else cursor
            stop = attempt["end"] if attempt else None
            cursor = self.phase_end if p == self.phase else stop or start + p["duration_min"] * MIN
            times[key] = dict(planned=start, actual=start if attempt else None,
                              effective=cursor, end=stop, future=future)
            future |= p == self.phase
        return times, self.end or cursor

    def anchor(self, anchor, times, brew_end):
        event, ref = anchor["event"], anchor["ref_id"]
        shift = anchor["offset_min"] * MIN
        stop = None
        if event == "brew_start_actual":
            label, instant = "bryggestart", self.start
            stop = self.start
        elif event in ("brew_end_actual", "brew_end_effective"):
            label, instant = ("bryggeslutt", brew_end) if event.endswith("effective") else (
                "faktisk bryggeslutt", self.end)
            stop = self.end
        elif event.startswith("phase_"):
            t = times[ref]
            label = self.by_id[ref]["title"]
            if event == "phase_start_planned":
                instant = t["planned"]
            elif event == "phase_start_actual":
                instant = stop = t["actual"]
            else:
                stop = t["end"]
                instant = t["effective"] if event == "phase_end_effective" else stop
        else:
            key = ref[:2]
            t, phase = times[key], self.by_id[key]
            point = next(p for p in phase["items"] if p["id"] == ref)
            label = point["name"]
            result = None if t["future"] else self.results.get(key, {}).get(ref)
            if result and (event == "phasepoint_due" or result["kind"] == "confirmed"
                           or (event == "phasepoint_reached" and result["kind"] == "reached")):
                stop = result["at"]
            instant = stop
            if event == "phasepoint_due":
                base = t["effective"] if point["time"]["reference"] == "phase_end" else t["planned"]
                instant = self.due.get(ref, base + point["time"]["offset_min"] * MIN)
        return (instant + shift if instant is not None else None,
                stop + shift if stop is not None else None, label)

    def timers(self):
        times, brew_end = self.time_map()
        for timer in ordered(t for t in self.plan["timers"] if t["enabled"]):
            start, _, label = self.anchor(timer["start"], times, brew_end)
            end, stop, target = self.anchor(timer["end"], times, brew_end)
            status, display = "Venter på start", "Venter på " + label
            if start is not None and self.now >= start:
                now = stop or self.now
                pause = pause_between(self.pauses, start, now)
                follow = timer["pause_behavior"] == "follow_pause"
                value = None
                if timer["mode"] == "count_up":
                    value = max(0, now - start - (pause if follow else 0))
                elif end is not None:
                    value = end - now - (pause if not follow and not stop else 0)
                if value is None:
                    status, display = "Venter på slutt", "Venter på " + target
                else:
                    status = "Fullført" if stop else "Over tiden" if value < 0 else "Aktiv"
                    display = duration(abs(value)) + (" over tiden" if value < 0 else "")
            yield dict(name=timer["text"], status=status, display_text=display, start=start, end=end)

    def project(self, values, attrs, local):
        elapsed = self.elapsed
        total = self.phase["duration_min"] if self.active else 0
        rest = self.phase_end - self.now if self.active else 0
        values.update(status=self.status, aktiv_fase=self.phase["title"] if self.active else "Ikke startet",
                      faseoversikt=f"{len(self.phases)} faser", fasepunktoversikt=f"{len(self.items)} fasepunkter",
                      tid_til_ferdig_bryggedag=duration(self.remaining) if self.phases else "Ikke beregnet",
                      estimert_ferdig_bryggedag=local(self.now + self.remaining, "%H:%M") if self.phases else "Ikke beregnet")
        attrs["aktiv_fase"] = dict(planned_duration_min=total, elapsed_min=elapsed // MIN,
                                   remaining_min=ceil(rest / MIN), overtime_min=max(0, elapsed // MIN - total),
                                   progress_percent=int(elapsed * 100 / (total * MIN) + .5) if total else 0)
        attrs["faseoversikt"] = dict(phases=[
            dict(title=p["title"], duration_min=p["duration_min"],
                 status="Fullført" if self.end or n < self.index else "Aktiv" if n == self.index else "Kommende")
            for n, p in enumerate(self.phases)])
        rows = []
        for i in self.items:
            delta = self.due[i["id"]] - self.now
            timing = i["time"]
            ref = "faseslutt" if timing["reference"] == "phase_end" else "fasestart"
            state = "Forfalt" if delta <= 0 else "Neste" if i == self.upcoming else "Kommende"
            if i["id"] in self.done:
                state = "Bekreftet" if i["requires_confirmation"] else "Passert"
            rows.append(dict(id=i["id"], name=i["name"], type=TYPES[i["type"]], description=i["description"],
                             expected_value=i["expected_value"], requires_confirmation=i["requires_confirmation"],
                             time_until_due=duration(delta), status=state, timing=f"{timing['offset_min']} min fra {ref}"))
        attrs["fasepunktoversikt"] = dict(phasepoints=rows)
        item = self.upcoming or {}
        delta = self.due[item["id"]] - self.now if item else None
        values["neste_fasepunkt"] = "Ingen" if not item else "Forfalt" if delta <= 0 else "Kommende"
        attrs["neste_fasepunkt"] = dict(phasepoint_id=item.get("id"), phasepoint_name=item.get("name"),
                                        time_until_due=duration(delta) if item else None,
                                        requires_confirmation=item.get("requires_confirmation"))
        timers = [{k: t[k] for k in ("name", "status", "display_text")} for t in self.timers()]
        values["timeroversikt"] = f"{len(timers)} timere"
        attrs["timeroversikt"] = dict(timers=timers)
        n = self.note
        values["siste_fasepunktkommentar"] = local(n["at"], "%H:%M:%S") if n else "Ingen kommentar"
        attrs["siste_fasepunktkommentar"] = dict(phase_title=self.by_id[n["phase"]]["title"] if n else None,
            phasepoint_name=n["name"] if n else None, comment_text=n["text"] if n else None)
