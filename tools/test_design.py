"""Tests of the proposed data contract and traceability, not the HA integration."""
import copy
import unittest

from jsonschema import Draft202012Validator

from design import read_sources, validate


class Design(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.req, cls.old, cls.schema = read_sources()

    def contract(self, name, data, expected=True):
        v = Draft202012Validator({"$defs": self.schema["$defs"], "$ref": "#/$defs/" + name})
        self.assertEqual(v.is_valid(data), expected, str(next(v.iter_errors(data), ""))[:300])

    def test_source(self):
        validate(self.req, self.old, self.schema)

    def test_broken_evidence(self):
        for edit in ({"id": "S02"}, {"kontrakter": ["Ukjent"]}, {"bevis": ["passed"]}, {"test": {"id": "X"}}):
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
                 requires_confirmation=True)
        self.contract("Punkt", p)
        self.contract("Punkt", dict(p, enabled=False, name=""))
        for edit in (dict(name=" "), dict(id=0), dict(offset_min=-1441), dict(priority=True),
                     dict(enabled=1), dict(type="invalid"), dict(description="x" * 8193), dict(extra=1)):
            self.contract("Punkt", {**p, **edit}, False)

    def test_new_plan(self):
        phases = [dict(id=i, order_id=i, title=str(i), enabled=True, duration_min=10, items=[])
                  for i in range(1, 17)]
        plan = dict(schema_version="2.0", note="", phases=phases, timers=[])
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
                 action="confirm", point_id=4, note=None, confirmed=False)
        self.contract("Kommando", c)
        for edit in (dict(source="system"), dict(action="confirm_early"), dict(point_id=None),
                     dict(action="note"), dict(action="erase"), dict(revision="1")):
            self.contract("Kommando", {**c, **edit}, False)
        self.contract("Kommando", dict(c, action="confirm_early", confirmed=True))

    def test_restore(self):
        x = dict(boot_id="b1", source="journal", status="running", elapsed_ms=263000,
                 phase_duration_ms=600000, relation="next", delta_ms=-337000)
        d = dict(plan=None, template_id=None, template_revision=None, note=None, restored=x, outcome=None,
                 command=None, reason=None, delayed=None, timezone=None, version="test")
        event = dict(schema_version="1.0", session_id="s1", seq=7, revision=5, kind="state_restored",
                     at_ms=1800000263000, source="system", request_id=None, phase_id=2, attempt=1,
                     point_id=1, due_ms=1800000600000, payload=d)
        self.contract("Hendelse", event)
        self.contract("Hendelse", dict(event, source="operator"), False)
        self.contract("Hendelse", dict(event, payload=dict(d, restored=None)), False)
        self.contract("Gjenoppretting", dict(x, relation="none"), False)

    def test_response(self):
        r = dict(request_id="abc", result="rejected", resource_id=None, revision=None, error=None)
        self.contract("Svar", r, False)
        self.contract("Svar", dict(r, error=dict(code="invalid", message="Kontroller felt", path="title",
                                                sheet="Faser", row=2, column="C")))


if __name__ == "__main__":
    unittest.main()
