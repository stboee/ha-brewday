"""P1: deterministic journal fold. No database, HA, client state or wall clock."""
from .contracts import Fault, require
from .plans import ordered, points, due_offset

MIN = 60_000
CLOSE = {"finished": "completed", "aborted": "ended"}
RESULT = {"confirmed", "reached", "skipped"}


def overlap(intervals, left, right):
    return sum(max(0, min(right, end) - max(left, start)) for start, end in intervals)


def invariant(ok):
    if not ok:
        raise Fault("corrupt", "Ugyldig journalovergang. Undersøk en kopi før videre bruk.")


class Run:
    def __init__(self, sid, plan, events):
        self.sid, self.plan = sid, plan
        self.phases = ordered(plan["phases"])
        self.index = -1
        self.events = []
        self.opened, self.closed, self.results = {}, {}, {}
        self.pauses = []
        self.paused = self.last_note = self.terminal = None
        self.revision = 0
        for event in events:
            self.apply(event)
        if events:
            invariant(self.terminal or self.active)

    @property
    def phase(self):
        return self.phases[self.index]

    @property
    def pid(self):
        return self.phase["id"]

    @property
    def active(self):
        return self.index >= 0 and not self.terminal and self.pid not in self.closed

    def apply(self, event):
        kind, now = event["kind"], event["at_ms"]
        pid, point = event["phase_id"], event["point_id"]
        rev = event["revision"]
        invariant(not self.terminal and self.sid == event["session_id"]
                  and event["seq"] == len(self.events) + 1
                  and (not self.events or now >= self.events[-1]["at_ms"])
                  and self.revision <= rev <= self.revision + 1)
        invariant((not self.events) == (kind == "started"))
        if kind == "started":
            invariant(rev == 1 and pid is None)
        elif kind == "phase_opened":
            invariant(not self.active and self.paused is None and self.index + 1 < len(self.phases))
            self.index += 1
            invariant(self.pid == pid and event["attempt"] == 1)
            self.opened[pid] = now
        elif kind in CLOSE:
            invariant(self.index >= 0 and self.pid in self.closed and self.paused is None)
            invariant(kind != "finished" or self.index == len(self.phases) - 1)
            self.terminal = CLOSE[kind]
        elif kind == "operator_action":
            invariant(self.index >= 0)
        else:
            invariant(self.active and self.pid == pid and event["attempt"] == 1)
            if kind == "paused":
                invariant(self.paused is None)
                self.paused = now
            elif kind == "resumed":
                invariant(self.paused is not None)
                self.pauses.append((self.paused, now))
                self.paused = None
            elif kind == "phase_closed":
                invariant(self.paused is None and not self.remaining())
                self.closed[pid] = now
            elif kind in RESULT or kind == "noted":
                item = next((i for i in points(self.phase) if i["id"] == point), None)
                invariant(item is not None)
                if kind == "noted":
                    self.last_note = event
                else:
                    invariant(self.paused is None and (pid, point) not in self.results)
                    invariant(event["due_ms"] == self.due(item, now))
                    if kind == "confirmed":
                        invariant(self.manual() == point)
                    if kind == "reached":
                        invariant(not item["requires_confirmation"] and event["due_ms"] <= now)
                    self.results[pid, point] = event
            elif kind == "state_restored":
                invariant(self.restoration(now) == {k: v for k, v in event["payload"]["restored"].items()
                                                    if k not in ("boot_id", "source")})
                target, due, _ = self.target(now)
                invariant((point, event["due_ms"]) == (target, due))
            else:
                invariant(False)
        self.revision = rev
        self.events.append(event)

    def begin(self, now, request=None):
        require(not self.events or now >= self.events[-1]["at_ms"],
                "Klokken ligger før siste hendelse. Kontroller tiden.", code="conflict")
        self.now, self.req = now, request
        self.tx = self.revision + 1

    def emit(self, kind, *, pid=None, point=None, due=None, system=False, **details):
        payload = dict(template_id=None, template_revision=None, note=None, restored=None,
                       outcome=None, command=None, reason=None, delayed=None, timezone=None,
                       version=None, photos=[])
        payload.update(details)
        self.apply(dict(schema_version="2.1", session_id=self.sid, seq=len(self.events) + 1,
                        revision=self.tx, kind=kind, at_ms=self.now,
                        source="system" if system else "operator", request_id=None if system else self.req,
                        phase_id=pid, attempt=1 if pid is not None else None, point_id=point,
                        due_ms=due, payload=payload))

    def audit(self, action, result):
        self.emit("operator_action", command=action, outcome=result,
                  pid=self.pid if self.active else None)

    def intervals(self, now):
        return self.pauses + ([(self.paused, now)] if self.paused is not None else [])

    def elapsed(self, now):
        start = self.opened[self.pid]
        return now - start - overlap(self.intervals(now), start, now)

    def due(self, item, now):
        previous = self.results.get((self.pid, item["id"]))
        if previous:
            return previous["due_ms"]
        return now - self.elapsed(now) + due_offset(self.phase, item)

    def remaining(self):
        return [i for i in points(self.phase) if (self.pid, i["id"]) not in self.results]

    def manual(self):
        return next((i["id"] for i in self.remaining() if i["requires_confirmation"]), None)

    def status(self, now):
        if self.terminal:
            return self.terminal
        if self.paused is not None:
            return "paused"
        if any(i["requires_confirmation"] and self.due(i, now) <= now for i in self.remaining()):
            return "waiting_event"
        return "waiting_confirmation" if self.elapsed(now) >= self.phase["duration_min"] * MIN else "running"

    def target(self, now):
        todo = self.remaining()
        if todo:
            return todo[0]["id"], self.due(todo[0], now), "next"
        last = next((e for e in reversed(self.events)
                     if e["phase_id"] == self.pid and e["kind"] in RESULT), None)
        return (last["point_id"], last["due_ms"], "previous") if last else (None, None, "none")

    def restoration(self, now):
        _, due, relation = self.target(now)
        return dict(status=self.status(now), elapsed_ms=self.elapsed(now),
                    phase_duration_ms=self.phase["duration_min"] * MIN, relation=relation,
                    delta_ms=None if due is None else now - due)

    def advance(self, delayed=False):
        if self.paused is not None:
            return
        for item in self.remaining():
            due = self.due(item, self.now)
            if due > self.now:
                break
            if not item["requires_confirmation"]:
                self.emit("reached", pid=self.pid, point=item["id"], due=due, system=True, delayed=delayed)

    def restore(self, now, boot, version):
        if not self.active or any(e["kind"] == "state_restored" and
                                 e["payload"]["restored"]["boot_id"] == boot for e in self.events):
            return
        self.begin(now)
        self.advance(delayed=True)
        point, due, _ = self.target(now)
        info = dict(boot_id=boot, source="journal", **self.restoration(now))
        self.emit("state_restored", system=True, pid=self.pid, point=point, due=due,
                  restored=info, version=version)

    def start(self, now, data, timezone, version):
        self.begin(now, data["request_id"])
        self.emit("started", template_id=data["template_id"], template_revision=data["template_revision"],
                  timezone=timezone, version=version)
        self.emit("phase_opened", pid=self.phases[0]["id"])
        self.audit("start", "applied")
        self.advance()

    def act(self, now, data, ignored):
        self.begin(now, data["request_id"])
        action = data["action"]
        if ignored:
            self.audit(action, "ignored")
            return "ignored", None
        try:
            require((data["revision"], data["phase_id"], data["attempt"]) == (self.revision, self.pid, 1),
                    "Gammelt mål. Les siste visning før nytt trykk.", code="conflict")
            if self.paused is not None:
                require(action in ("note", "end", "resume"), "Fortsett først.", code="conflict")
            else:
                require(action != "resume", "Brygget er ikke pauset.", code="conflict")
            if action in ("note", "confirm"):
                item = next((p for p in points(self.phase) if p["id"] == data["point_id"]), None)
                require(item is not None, "Punktet finnes ikke i forsøket.", code="conflict")
                if action == "confirm":
                    require(self.manual() == item["id"], "Feil bekreftelsesmål.", code="conflict")
            if action == "next" and not data["confirmed"]:
                require(not any(i["requires_confirmation"] or self.due(i, now) > now
                                for i in self.remaining()), "Bekreft hopp over uferdige punkter.")
        except Fault as exc:
            self.audit(action, "rejected")
            return "rejected", exc.error

        self.advance()
        self.audit(action, "applied")
        if action == "pause":
            self.emit("paused", pid=self.pid)
        elif action == "resume":
            self.emit("resumed", pid=self.pid)
            self.advance()
        elif action in ("confirm", "note"):
            self.emit("confirmed" if action == "confirm" else "noted", pid=self.pid,
                      point=item["id"], due=self.due(item, now), note=data["note"])
        elif action in ("next", "end"):
            if self.paused is not None:
                self.emit("resumed", pid=self.pid)
            for item in self.remaining():
                self.emit("skipped", pid=self.pid, point=item["id"], due=self.due(item, now), reason=action)
            self.emit("phase_closed", pid=self.pid, reason=action)
            if action == "end" or self.index + 1 == len(self.phases):
                self.emit("aborted" if action == "end" else "finished")
            else:
                self.emit("phase_opened", pid=self.phases[self.index + 1]["id"])
                self.advance()
        return "applied", None

    def projection(self, now):
        """AP4b live view. A replay never generates a new event."""
        invariant(self.active)
        current = self.phase
        phase_end = now - self.elapsed(now) + current["duration_min"] * MIN
        future = self.phases[self.index + 1:]
        brew_end = max(phase_end, now) + sum(p["duration_min"] * MIN for p in future)
        targets = []
        for i in points(current):
            done = self.results.get((self.pid, i["id"]))
            due = self.due(i, now)
            state = done["kind"] if done else ("due" if due <= now else "upcoming")
            targets.append(dict(point=i, due_ms=due, state=state))
        confirm = self.manual() if self.paused is None else None
        allowed = ["pause", "next"] if self.paused is None else ["resume"]
        allowed += ["note"] if targets else []
        allowed += ["confirm"] if confirm is not None else []
        phases = [dict(phase_id=p["id"], title=p["title"], duration_min=p["duration_min"],
                       attachments=[], state="closed" if i < self.index else "current" if i == self.index
                       else "pending") for i, p in enumerate(self.phases)]
        return dict(session_id=self.sid, revision=self.revision, now_ms=now, phase_id=self.pid,
                    attempt=1, status=self.status(now), elapsed_ms=self.elapsed(now),
                    phase_end_ms=phase_end, brew_end_ms=brew_end, phases=phases, points=targets,
                    last_note=self.last_note, confirm_point_id=confirm, allowed=allowed + ["end"],
                    timers=self.measurements(now), template_attachments=[])

    def measurements(self, now):
        if self.terminal:
            now = self.events[-1]["at_ms"]
        pauses = self.intervals(now)
        anchors = {("brew_start_actual", None, None): (self.events[0]["at_ms"], True)}
        cursor = self.events[0]["at_ms"]
        for phase in self.phases:
            pid = phase["id"]
            start = self.opened.get(pid, cursor)
            if self.terminal and pid not in self.opened:
                break
            stop = self.closed.get(pid)
            shift = overlap(pauses, start, stop if stop is not None else now)
            if pid in self.opened:
                anchors["phase_start_actual", pid, None] = start, True
            anchors["phase_start_planned", pid, None] = start, pid in self.opened
            if stop is not None:
                anchors["phase_end_actual", pid, None] = stop, True
                cursor = stop
            else:
                cursor = start + phase["duration_min"] * MIN + shift
            anchors["phase_end_effective", pid, None] = cursor, stop is not None
            for item in points(phase):
                key = item["id"]
                result = self.results.get((pid, key))
                due = result["due_ms"] if result else start + shift + due_offset(phase, item)
                anchors["phasepoint_due", pid, key] = due, False
                if result and result["kind"] != "skipped":
                    anchors["phasepoint_reached", pid, key] = result["at_ms"], True
                    if result["kind"] == "confirmed":
                        anchors["phasepoint_confirmed", pid, key] = result["at_ms"], True
            if pid == self.pid and not self.terminal:
                cursor = max(cursor, now)
        if self.terminal:
            anchors["brew_end_actual", None, None] = now, True
        anchors["brew_end_effective", None, None] = cursor, bool(self.terminal)

        def resolve(a):
            time, actual = anchors.get((a["event"], a["phase_id"], a["point_id"]), (None, False))
            return (None if time is None else time + a["offset_min"] * MIN), actual

        rows = []
        for timer in ordered(self.plan["timers"]):
            start, _ = resolve(timer["start"])
            end, actual = resolve(timer["end"])
            value = None
            state = "waiting"
            if start is not None and start <= now:
                done = actual and end <= now
                until = end if done else now
                elapsed = until - start
                down = timer["mode"] == "count_down"
                if timer["pause_behavior"] == "follow_pause":
                    elapsed -= overlap(pauses, start, until)
                if not down:
                    value = elapsed
                elif end is not None:
                    value = end - until
                    # Planned end already moves with pause. Undo that shift for wall time.
                    if not actual and timer["pause_behavior"] == "continue":
                        value -= overlap(pauses, start, until)
                state = ("completed" if done or self.terminal else "waiting_end" if down and end is None
                         else "overdue" if down and value < 0 else "active")
            rows.append(dict(timer_id=timer["id"], text=timer["text"], state=state,
                             start_ms=start, end_ms=end, value_ms=value))
        return rows
