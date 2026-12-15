"""Tests of the proposed data contract and traceability, not the HA integration."""
import copy
import unittest

from jsonschema import Draft202012Validator

from design import read_sources, storage_pages, validate


class Design(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.req, cls.old, cls.schema = read_sources()

    def contract(self, name, data, expected=True):
        v = Draft202012Validator({"$defs": self.schema["$defs"], "$ref": "#/$defs/" + name})
        self.assertEqual(v.is_valid(data), expected, str(next(v.iter_errors(data), ""))[:300])

    def test_source(self):
        validate(self.req, self.old, self.schema)

    def test_reference_columns(self):
        pages = storage_pages(self.req, self.schema)
        self.assertNotIn(".None", pages["D14a"])
        for target in ("sessions.session_id", "events.session_id", "events.seq",
                       "phase_points.rev_key", "phase_points.phase_id", "phase_points.point_id"):
            self.assertIn(target + " · ", pages["D14a"])

    def test_broken_evidence(self):
        for edit in ({"id": "S02"}, {"kontrakter": ["Ukjent"]}, {"bevis": ["passed"]},
                     {"implementasjon": "README.md"}, {"bevis": []}, {"status": "godkjent"},
                     {"test": {"id": "X"}}):
            changed = copy.deepcopy(self.req)
            changed["krav"][0].update(edit)
            with self.assertRaises(ValueError):
                validate(changed, self.old, self.schema)

    def test_orphan(self):
        changed = copy.deepcopy(self.old)
        changed["rader"][0]["til"] = ["ZZ"]
        with self.assertRaises(ValueError):
            validate(self.req, changed, self.schema)

    def test_point(self):
        p = dict(id=16, priority=5, enabled=True, type="addition", name="Humle",
                 description="Ø" * 4096, expected_value="", reference="phase_end", offset_min=-10,
                 requires_confirmation=True, attachments=[])
        self.contract("Punkt", p)
        self.contract("Punkt", dict(p, enabled=False, name=""))
        for edit in (dict(name=" "), dict(id=0), dict(offset_min=-1441), dict(priority=True),
                     dict(enabled=1), dict(type="invalid"), dict(description="x" * 8193), dict(extra=1)):
            self.contract("Punkt", {**p, **edit}, False)

    def test_new_plan(self):
        phases = [dict(id=i, order_id=i, title=str(i), enabled=True, duration_min=10, items=[], attachments=[])
                  for i in range(1, 17)]
        plan = dict(schema_version="2.1", attachments=[], note="", phases=phases, timers=[])
        self.contract("Template", plan)
        self.contract("Template", dict(plan, schema_version="1.0"), False)
        self.contract("Template", dict(plan, phases=[dict(phases[0], enabled=False)]), False)

    def test_anchor(self):
        a = dict(event="phasepoint_due", phase_id=2, point_id=1, offset_min=-5)
        self.contract("Anker", a)
        self.contract("Anker", dict(a, point_id=None), False)
        self.contract("Anker", dict(a, event="brew_start_actual"), False)

    def test_command(self):
        c = dict(request_id="c1", session_id="s1", revision=1, phase_id=2, attempt=1,
                 action="confirm", point_id=4, note=None, photos=[], confirmed=False)
        self.contract("Kommando", c)
        for edit in (dict(source="system"), dict(action="confirm_early"), dict(point_id=None),
                     dict(action="note"), dict(action="erase"), dict(revision="1")):
            self.contract("Kommando", {**c, **edit}, False)
        self.contract("Kommando", dict(c, action="confirm_early", confirmed=True), False)
        self.contract("Kommando", dict(c, confirmed=True), False)

    def test_start_choices(self):
        data = dict(request_id="q1", template_id="t1", template_revision=1)
        self.contract("Start", data, False)
        for choice in ("clean", "saved", "discarded", "cancel", "dirty"):
            self.contract("Start", dict(data, draft_choice=choice), choice not in ("cancel", "dirty"))

    def test_dynamic_timers(self):
        phase = dict(id=1, order_id=1, enabled=True, title="Kok", duration_min=60, items=[], attachments=[])
        start = dict(event="brew_start_actual", phase_id=None, point_id=None, offset_min=0)
        timers = [dict(id=i, order_id=i, enabled=True, text="T" + str(i), mode="count_up",
                       pause_behavior="follow_pause", start=start, end=dict(start, event="brew_end_actual"))
                  for i in range(1, 41)]
        for n in (0, 4, 15, 16, 40):
            self.contract("Template", dict(schema_version="2.1", attachments=[], note="", phases=[phase], timers=timers[:n]))

    def test_preview_before_change(self):
        p = dict(request_id="m1", action="delete", group="sessions", stage="preview", keep=None,
                 plan_id=None, confirmed=False, source_revision=None, upload_id=None, ids=["s1"])
        self.contract("Vedlikehold", p)
        self.contract("Vedlikehold", dict(p, stage="apply", plan_id="p1", confirmed=True))
        for edit in [dict(ids=[]), dict(ids=["s1", "s1"]), dict(stage="apply"), dict(confirmed=True),
                     dict(stage="apply", confirmed=True), dict(group="system"), dict(keep=3),
                     dict(action="repair"), dict(action="reset")]:
            self.contract("Vedlikehold", dict(p, **edit), False)
        p.update(group="system", action="repair", ids=[])
        self.contract("Vedlikehold", p)
        self.contract("Vedlikehold", dict(p, action="check", stage="apply", plan_id="p1", confirmed=True), False)
        p.update(group="reports", action="prune", keep=100)
        self.contract("Vedlikehold", p)
        self.contract("Vedlikehold", dict(p, keep=0), False)
        p.update(group="backup", action="restore", keep=None)
        self.contract("Vedlikehold", p, False)
        self.contract("Vedlikehold", dict(p, upload_id="u1"))

    def test_export_selection(self):
        p = dict(request_id="x1", group="templates", ids=["t1"], format="xlsx")
        self.contract("Overføring", p)
        for edit in [dict(ids=[]), dict(ids=["t1", "t2"]), dict(group="sessions"), dict(format="sql")]:
            self.contract("Overføring", dict(p, **edit), False)
        self.contract("Overføring", dict(p, group="backup", ids=[], format="sqlite"))
        self.contract("Overføring", dict(p, group="backup", ids=[], format="json"), False)

    def test_export_groups(self):
        p = dict(format="2.1", group="settings", templates=[], sessions=[], settings=dict(default_keep=100))
        self.contract("Utveksling", p)
        for edit in [dict(settings=None), dict(settings=dict(default_keep=0)), dict(group="sessions"),
                     dict(group="sessions", settings=None), dict(format="1.1"), dict(path="local")]:
            self.contract("Utveksling", dict(p, **edit), False)

    def test_session_roundtrip_shape(self):
        phase = dict(id=1, order_id=1, title="Kok", enabled=True, duration_min=60, items=[], attachments=[])
        plan = dict(schema_version="2.1", attachments=[], note="Øl", phases=[phase], timers=[])
        empty = dict.fromkeys(self.schema["$defs"]["Data"]["required"])
        empty["photos"] = []
        start = dict(empty, template_id="t1", template_revision=2,
                     timezone="Europe/Oslo", version="test")
        row = dict(schema_version="2.1", session_id="s1", revision=1, seq=1, kind="started",
                   at_ms=1800000000000, source="system", request_id=None, phase_id=None, attempt=None,
                   point_id=None, due_ms=None, payload=start)
        end = dict(row, revision=2, seq=2, kind="finished", payload=empty)
        pack = dict(session_id="s1", status="completed", events=[row, end])
        revision = dict(template_id="t1", revision=2, name="IPL", saved_ms=42, plan=plan)
        transfer = dict(format="2.1", group="sessions", templates=[revision], sessions=[pack], settings=None)
        self.contract("Utveksling", transfer)
        self.contract("Utveksling", dict(transfer, templates=[]), False)
        for edit in [dict(status="running"), dict(status="ended"), dict(events=[end, row]),
                     dict(events=[dict(row, payload=dict(start, plan=plan)), end])]:
            self.contract("Sesjonspakke", dict(pack, **edit), False)

    def test_maintenance_gate(self):
        for owner in ("backup", "start", "restore"):
            for activity in ("active", "uncertain", "idle"):
                self.contract("Driftsport", dict(owner=owner, activity=activity), activity == "idle")
        manifest = dict(format="2.1", backup_id="b1", created_ms=3, data_version=3, integration_version="v",
                        active_session_id=None, size_bytes=8192, digest="a"*64)
        self.contract("Kopimanifest", manifest)
        self.contract("Kopimanifest", dict(manifest, size_bytes=3 * 1024**3))
        self.contract("Kopimanifest", dict(manifest, size_bytes=2**53), False)
        self.contract("Kopimanifest", dict(manifest, active_session_id="s1"), False)
        self.contract("Kopimanifest", dict(manifest, data_version=1), False)

    def test_hide_and_purge_are_distinct(self):
        p = dict(request_id="m2", action="hide", group="templates", stage="preview", keep=None,
                 plan_id=None, confirmed=False, source_revision=None, upload_id=None, ids=["t1"])
        self.contract("Vedlikehold", p)
        self.contract("Vedlikehold", dict(p, action="delete"), False)
        self.contract("Vedlikehold", dict(p, action="purge_revision"), False)
        self.contract("Vedlikehold", dict(p, action="purge_revision", source_revision=1))
        self.contract("Vedlikehold", dict(p, group="sessions"), False)

    def test_report_status(self):
        p = dict(session_id="s1", revision=2, status="ended", report_state="removed", report=None, error=None)
        self.contract("Sluttvisning", p)
        for edit in [dict(report_state="ready"), dict(report_state="failed"), dict(status="running")]:
            self.contract("Sluttvisning", dict(p, **edit), False)

    def test_restore(self):
        x = dict(boot_id="b1", source="journal", status="running", elapsed_ms=263000,
                 phase_duration_ms=600000, relation="next", delta_ms=-337000)
        d = dict(template_id=None, template_revision=None, note=None, photos=[], restored=x, outcome=None,
                 command=None, reason=None, delayed=None, timezone=None, version="test")
        event = dict(schema_version="2.1", session_id="s1", seq=7, revision=5, kind="state_restored",
                     at_ms=1800000263000, source="system", request_id=None, phase_id=2, attempt=1,
                     point_id=1, due_ms=1800000600000, payload=d)
        self.contract("Hendelse", event)
        self.contract("Hendelse", dict(event, source="operator"), False)
        self.contract("Hendelse", dict(event, payload=dict(d, restored=None)), False)
        self.contract("Gjenoppretting", dict(x, relation="none"), False)

    def test_local_or_external(self):
        photo = dict(media_id="pump", revision=1, session_id=None, name="Pumpe", saved_ms=20,
                     filename="Pumpe.jpg", mime="image/jpeg", size_bytes=7, digest="a"*64, url=None)
        self.contract("Medieoriginal", photo)
        link = dict(photo, url="https://example.org/pump", filename=None, mime=None,
                    size_bytes=None, digest=None)
        self.contract("Medieoriginal", link)
        for url in ("", "http://example.org", "javascript:noop", "https://a@b", "https://"):
            self.contract("Medieoriginal", dict(link, url=url), False)
        for edit in (dict(url=link["url"]), dict(mime="text/html"), dict(filename="../n.jpg"),
                     dict(size_bytes=16777217), dict(session_id="s", mime="application/pdf"),
                     dict(session_id="s", revision=2), dict(content="anything")):
            self.contract("Medieoriginal", dict(photo, **edit), False)
        self.contract("Medieoriginal", dict(photo, mime="video/mp4", filename="x.mp4", size_bytes=268435456))
        self.contract("Medieoriginal", dict(link, session_id="s"), False)
        upload = dict(request_id="q", media_id=None, base_revision=None, name="Pumpe", upload_id="u", url=None)
        self.contract("Medievalg", upload)
        self.contract("Medievalg", dict(upload, url=link["url"]), False)
        self.contract("Medievalg", dict(upload, media_id="a"), False)

    def test_excel_binding(self):
        row = dict(level="point", phase_id=7, point_id=4, position=1, title="Kobling",
                   media_id="pump", revision=2, filename="pumpe.png", url=None)
        for level, phase, point in (("template", None, None), ("phase", 7, None), ("point", 7, 4)):
            self.contract("Vedleggsrad", dict(row, level=level, phase_id=phase, point_id=point))
        self.contract("Vedleggsrad", dict(row, filename=None, url="https://example.org/view"))
        for changes in (dict(level="phase"), dict(level="template"), dict(phase_id=None), dict(point_id=0),
                        dict(position="1"), dict(url="https://example.org/view"), dict(filename=None),
                        dict(level="session"), dict(revision=None)):
            self.contract("Vedleggsrad", dict(row, **changes), False)

    def test_photo_command(self):
        pick = dict(upload_id="u", position=1, title="Skum")
        note = dict(request_id="m", session_id="s", revision=5, phase_id=1, attempt=1,
                    action="note", point_id=2, note="Etter kok", confirmed=False, photos=[pick])
        self.contract("Kommando", note)
        self.contract("Kommando", dict(note, photos=[]))
        self.contract("Kommando", dict(note, action="confirm", note=None), False)
        self.contract("Kommando", dict(note, photos=[dict(pick, position=0)]), False)
        self.contract("Kommando", dict(note, photos=[dict(pick, path="x")]), False)
        payload = dict.fromkeys(self.schema["$defs"]["Data"]["required"])
        payload.update(note="Skum", photos=[dict(media_id="a", revision=1, position=1, title="Skum")])
        event = dict(schema_version="2.1", session_id="s", seq=3, revision=2, kind="noted", at_ms=50,
                     source="operator", request_id="m", phase_id=1, attempt=1, point_id=2,
                     due_ms=100, payload=payload)
        self.contract("Hendelse", event)
        self.contract("Hendelse", dict(event, kind="confirmed", payload=dict(payload, note=None)), False)

    def test_usage_projection(self):
        location = dict(template_id="t", template_revision=3, level="phase", phase_id=1,
                        point_id=None, title="Pumpe", position=1, session_ids=["a", "b"])
        photo = dict(media_id="m", revision=1, session_id=None, name="Pumpe", saved_ms=42,
                     filename="p.png", mime="image/png", size_bytes=10, digest="a"*64, url=None)
        item = dict(original=photo, last_number=2, uses=[location])
        self.contract("Medierad", item)
        self.contract("Medierad", dict(item, uses=[]))
        self.contract("Medierad", dict(item, original=dict(photo, session_id="a")), False)
        self.contract("Mediebruk", dict(location, point_id=2), False)
        self.contract("Mediebruk", dict(location, session_ids=["a", "a"]), False)
        self.contract("Mediepakke", dict(format="2.1", group="media", document="none",
                                       document_digest=None, media=[dict(photo, session_id="a")],
                                       reports=[]), False)

    def test_media_operations(self):
        item = dict(request_id="r1", group="media", ids=["m"], format="zip")
        self.contract("Overføring", item)
        self.contract("Overføring", dict(item, group="templates"))
        self.contract("Overføring", dict(item, group="sessions"))
        workbook = dict(item, group="templates", format="xlsx_zip")
        self.contract("Overføring", workbook)
        self.contract("Overføring", dict(workbook, ids=["t1", "t2"]), False)
        self.contract("Overføring", dict(workbook, group="sessions"), False)
        for edit in (dict(group="settings"), dict(group="backup"), dict(ids=[]), dict(format="html")):
            self.contract("Overføring", dict(item, **edit), False)
        plan = dict(request_id="q", group="media", ids=["m"], stage="preview", source_revision=1,
                    action="purge_revision", keep=None, plan_id=None, upload_id=None, confirmed=False)
        self.contract("Vedlikehold", plan)
        self.contract("Vedlikehold", dict(plan, action="hide", source_revision=None), False)
        self.contract("Vedlikehold", dict(plan, source_revision=None), False)
        self.contract("Vedlikehold", dict(plan, ids=["m", "n"]), False)

    def test_response(self):
        r = dict(request_id="abc", result="rejected", replayed=False, resource_id=None, revision=None, error=None)
        self.contract("Svar", r, False)
        self.contract("Svar", dict(r, error=dict(code="invalid", message="Kontroller felt", path="title",
                                                sheet="Faser", row=2, column="C")))


if __name__ == "__main__":
    unittest.main()
