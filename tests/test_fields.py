"""One observable contrast per operation. Not a claim of full field coverage."""
import json

from test_runtime import CLIENT, IPL, Rig

# Response paths are evaluated on real results before the evidence is written.
PROBES = {
    "hello": ["panel_version", "compatible", "Feil versjon → avvist, riktig → godkjent"],
    "subscribe": ["–", "stream_seq", "Første bilde 1, neste 2, nytt abonnement 1"],
    "inspect": ["–", "gate.activity", "idle før start, active etterpå"],
    "plans": ["–", "0.name", "Tom liste → IPL"],
    "plan": ["revision", "plan.phases.0.duration_min", "Ukjent revisjon avvises, lagret revisjon gir 42"],
    "import": ["phases.0.duration_min", "candidate.phases.0.duration_min", "150 → 42 uten lagring"],
    "draft": ["dirty", "dirty", "true sperrer start, false frigir"],
    "publish": ["candidate", "revision", "Revisjon 1 med endret varighet leses tilbake"],
    "start": ["template_revision", "receipt.result", "Kladd sperrer, rent grunnlag starter"],
    "command": ["note", "result", "Godtatt kommentar finnes i journalen"],
    "receipt": ["request_id", "replayed", "Fremmed aktør avvises, egen kvittering gjenfinnes"],
    "archive": ["–", "0.category", "active → ended"],
    "history": ["session_id", "-1.payload.note", "Ukjent sesjon avvises, riktig sesjon viser notatet"],
    "close_status": ["session_id", "report_state", "Konflikt før slutt, pending etterpå"],
}


class RouteEffects(Rig):
    def test_route_effects(self):
        seen = set()

        def observe(op, result, expected):
            path = PROBES[op][1]
            for key in path.split("."):
                result = result[int(key) if isinstance(result, list) else key]
            self.assertIs(type(result), type(expected), op)
            self.assertEqual(result, expected, op)
            seen.add(op)

        observe("hello", self.call("hello", dict(CLIENT, panel_version="old")), False)
        observe("hello", self.call("hello", CLIENT), True)
        observe("subscribe", self.call("subscribe"), 1)
        observe("subscribe", self.s.snapshot("A"), 2)
        observe("subscribe", self.call("subscribe"), 1)
        observe("inspect", self.call("inspect"), "idle")
        observe("import", self.call("import", IPL), 150)
        raw = json.loads(IPL)
        raw["phases"][0]["duration_min"] = 42
        preview = self.call("import", json.dumps(raw).encode())
        observe("import", preview, 42)
        self.assertEqual(self.call("plans"), [])
        self.plan = preview["candidate"]
        self.publish()
        observe("publish", self.saved, 1)
        observe("plans", self.call("plans"), "IPL")
        sel = dict(template_id=self.tid, revision=1)
        self.assertEqual(self.call("plan", dict(sel, revision=2))["code"], "conflict")
        observe("plan", self.call("plan", sel), 42)
        mark = dict(template_id=self.tid, base_revision=1, dirty=True)
        observe("draft", self.call("draft", mark), True)
        observe("start", self.call("start", self.start), "rejected")
        observe("draft", self.call("draft", dict(mark, dirty=False)), False)
        started = self.call("start", dict(self.start, request_id=self.request()))
        observe("start", started, "applied")
        self.sid = started["receipt"]["resource_id"]
        self.assertEqual(self.view()["phase_end_ms"] - self.now, 42 * 60000)
        observe("inspect", self.call("inspect"), "active")
        cmd = self.data("note", 1, note="Kontroll A")
        observe("command", self.call("command", cmd), "applied")
        key = dict(request_id=cmd["request_id"])
        self.assertEqual(self.call("receipt", key, "B")["code"], "conflict")
        observe("receipt", self.call("receipt", key), True)
        self.assertEqual(self.call("history", dict(session_id="unknown"))["code"], "conflict")
        observe("history", self.log(), "Kontroll A")
        session = dict(session_id=self.sid)
        self.assertEqual(self.call("close_status", session)["code"], "conflict")
        observe("archive", self.call("archive"), "active")
        self.cmd("end")
        observe("archive", self.call("archive"), "ended")
        observe("close_status", self.call("close_status", session), "pending")
        self.assertEqual(seen, set(PROBES))
        self.assertEqual(seen, set(self.s.contracts.routes))
