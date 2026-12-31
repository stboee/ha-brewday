"""D18 design examples. Never touch an HA installation or operator data."""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_components"))
from bryggedagsassistent import archive
from bryggedagsassistent.contracts import encode

SCHEMA = json.loads((ROOT / "spec/edition2.schema.json").read_text(encoding="utf-8"))
VALIDATE = Draft202012Validator(SCHEMA)
PLAN = "2026-09-25-Gyllen-pils"
SESSION = "2026-09-25.12-40-12-" + PLAN
LIVE = "2026-09-25.21-58-45-2026-09-25-Gyllen-pils-brewday-report.html"
HISTORY = "2026-09-25.23-05-50-2026-09-25.12-40-12-2026-09-25-Gyllen-pils-historisk-rapport.html"


def record(n, *events):
    body = dict(version=2, session=SESSION, seq=n, at_ms=1790332812000, events=events)
    return encode(dict(**body, sha256=sha256(encode(body)).hexdigest())) + b"\n"


def inspect(data):
    """Model the verified prefix boundary. Never repair data in the reader."""
    count = 0
    for line in data.splitlines(keepends=True):
        if not line.endswith(b"\n"):
            return count, "tail" if count else "stop"
        try:
            row = json.loads(line)
            if (not VALIDATE.is_valid(row) or row.get("seq") != count + 1
                    or row.get("session") != SESSION or encode(row) + b"\n" != line
                    or row.pop("sha256") != sha256(encode(row)).hexdigest()):
                return count, "stop"
        except (ValueError, UnicodeError):
            return count, "stop"
        count += 1
    return count, "ok" if count else "stop"


class EditionTwo(unittest.TestCase):
    def test_pointer(self):
        Draft202012Validator.check_schema(SCHEMA)
        self.assertTrue(VALIDATE.is_valid(dict(active_session=SESSION)))
        for value in (None, "", "../" + SESSION, SESSION + "/log", SESSION + "\n"):
            self.assertFalse(VALIDATE.is_valid(dict(active_session=value)))
        self.assertFalse(VALIDATE.is_valid(dict(active_session=SESSION, events=[])))

    def test_template(self):
        plan = json.loads((ROOT / "tests/ipl-1.0.json").read_text(encoding="utf-8"))
        self.assertFalse(VALIDATE.is_valid(plan))
        plan.update(schema_version="2.0", files={"mesk.jpg": "0" * 64})
        phase = plan["phases"][1]
        phase["procedure"] = dict(title="Innmesk", steps=["Mål temperaturen."], attachments=[])
        point = phase["items"][0]
        point["procedure"] = dict(title="Meskekar", steps=[], attachments=["mesk.jpg"])
        VALIDATE.validate(plan)
        for path in ("../mesk.jpg", "a\\b.jpg", "b.jpg\n", "/x.jpg", "https://x/a.jpg",
                     "b.html", "c.svg", "a.jpg\x00.jpg"):
            with self.subTest(path=path):
                point["procedure"]["attachments"] = [path]
                self.assertFalse(VALIDATE.is_valid(plan))
        point["procedure"]["attachments"] = []
        self.assertFalse(VALIDATE.is_valid(plan))

    def test_scope(self):
        base = dict(kind="upload", file="termometer.jpg", caption="Etter omrøring", sha256="c" * 64)
        for fields in (dict(scope="session"), dict(scope="phase", phase="02", attempt=1),
                       dict(scope="point", phase="02", attempt=2, point="02_01")):
            self.assertEqual(inspect(record(1, base | fields)), (1, "ok"))
        for fields in (dict(scope="point", phase="02", point="02_01"),
                       dict(scope="phase", phase="02", attempt=0), dict(scope="session", point="02_01")):
            self.assertEqual(inspect(record(1, base | fields)), (0, "stop"))

    def test_torn_operation(self):
        first = record(1, dict(kind="phase_started", phase="01", attempt=1))
        change = record(2, dict(kind="phase_closed"), dict(kind="phase_started", phase="02", attempt=1))
        self.assertEqual(inspect(first + change), (2, "ok"))
        for length in range(1, len(change)):
            self.assertEqual(inspect(first + change[:length]), (1, "tail"))
        self.assertEqual(inspect(first[:10]), (0, "stop"))
        self.assertEqual(inspect(b""), (0, "stop"))

    def test_invalid_complete_line(self):
        first = record(1, dict(kind="paused"))
        second = record(2, dict(kind="resumed"))
        for wrong in (first, b"{}\n", b"\xff\n", second.replace(b"resumed", b"changed"),
                      second.replace(b'"seq":2', b'"seq":1,"seq":2'), record(3, dict(kind="resumed"))):
            self.assertEqual(inspect(first + wrong + second), (1, "stop"))

    def test_report_names_against_existing_writer(self):
        session = {"id": SESSION, "file": PLAN + ".json"}
        with TemporaryDirectory() as directory, patch.object(archive, "render", return_value=b"example"):
            writer = archive.Archive.__new__(archive.Archive)
            writer.zone = ZoneInfo("Europe/Oslo")
            writer.sessions = Path(directory) / "sessions"
            writer.records = {SESSION: "active"}
            writer.reports = Path(directory) / "sessions" / SESSION / "reports"
            writer.reports.mkdir(parents=True)
            for when, history, expected in (("19:58:45", False, LIVE), ("21:05:50", True, HISTORY)):
                now = datetime.fromisoformat("2026-09-25T" + when + "+00:00")
                name = writer.report(session, int(now.timestamp() * 1000), history)
                self.assertEqual(name, expected)
                self.assertEqual((writer.reports / expected).read_bytes(), b"example")
                self.assertIn(expected, (ROOT / "docs/D18.md").read_text(encoding="utf-8"))
