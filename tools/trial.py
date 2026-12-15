"""Offline P1a verification. Temporary archive only; never deploy to HA."""
import argparse
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile, ZipInfo

from release_check import check as check_versions

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "tests/p1a-result.json"
CODE = ROOT / "prototype/bryggedagsassistent"
SOURCES = ["spec/" + f for f in ("contracts.schema.json", "controls.yaml", "p1.yaml",
                                  "storage.sql", "requirements.yaml")]


def fingerprints():
    paths = [ROOT / name for name in SOURCES + ["tools/trial.py", "tools/requirements.txt", "CHANGELOG.md",
                                                "tools/p1.py", "tools/release_check.py",
                                                "tools/controls.py", "tools/design.py"]]
    for folder in (ROOT / "prototype", ROOT / "tests"):
        paths.extend(p for p in folder.rglob("*") if p.is_file() and p != REPORT and
                     p.suffix in {".py", ".js", ".mjs", ".json"})
    return {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}


def command(*args):
    return subprocess.run(args, cwd=ROOT, env=dict(os.environ, TRIAL_PYTHON=sys.executable),
                          check=True, stdout=subprocess.PIPE, encoding="utf8", timeout=90).stdout.strip()


SMOKE = """
from pathlib import Path
import sys
root = Path(sys.argv[1])
sys.path.insert(0, str(root))
from bryggedagsassistent.contracts import VERSION
from bryggedagsassistent.service import Service
assert 'bryggedagsassistent.sources' not in sys.modules
service = Service(root / 'trial.sqlite', create=True)
try:
    def call(op, data):
        return service.call('client', 'owner', True, op, data)
    assert call('hello', dict(api=1, panel_version=VERSION))['compatible']
    plan = call('import', Path(sys.argv[2]).read_bytes())['candidate']
    pub = call('publish', dict(operation='import', name='IPL', template_id=None,
               base_revision=None, request_id='import', candidate=plan))
    start = call('start', dict(template_id=pub['resource_id'], template_revision=1,
                 request_id='start', draft_choice='clean'))
    assert start['receipt']['result'] == 'applied'
finally:
    service.close()
"""


def package():
    sys.path.insert(0, str(ROOT / "prototype"))
    from bryggedagsassistent.contracts import VERSION, DOMAIN, encode
    from bryggedagsassistent.sources import sources
    manifest = json.loads((CODE / "manifest.json").read_bytes())
    if (manifest["version"] != VERSION or manifest["domain"] != DOMAIN or
            f'const VERSION = "{VERSION}";' not in (CODE / "panel.js").read_text("utf8")):
        raise ValueError("Ulik versjon eller identitet")
    with TemporaryDirectory() as work:
        archive = Path(work) / (DOMAIN + ".zip")
        root = Path(work) / "custom_components"
        files = {p.relative_to(CODE).as_posix(): p.read_bytes() for p in CODE.glob("*.py")
                 if p.name != "sources.py"}
        for name in ("manifest.json", "panel.js", "translations/en.json", "translations/nb.json"):
            files[name] = (CODE / name).read_bytes()
        files["runtime.json"] = encode(sources())
        if json.loads(files["translations/en.json"]) != json.loads((CODE / "strings.json").read_bytes()):
            raise ValueError("Ulik engelsk oversettelse")
        with ZipFile(archive, "w") as temp:
            for name, data in sorted(files.items()):
                temp.writestr(ZipInfo(name), data)
        with ZipFile(archive) as temp:
            if temp.namelist() != sorted(files) or "manifest.json" not in temp.namelist():
                raise ValueError("Marketplace krever flat arkivrot")
            temp.extractall(root / DOMAIN)
        for name, data in files.items():
            if (root / DOMAIN / name).read_bytes() != data:
                raise ValueError("Avvik ved utpakking: " + name)
        command(sys.executable, "-I", "-B", "-c", SMOKE, root, ROOT / "tests/ipl-1.0.json")
        return {"version": VERSION, "asset": archive.name, "layout": "domain-root", "sha256": sha256(archive.read_bytes()).hexdigest(),
                "files": sorted(files), "extracted_start": "ok"}


class Results(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed.append(test.id())


def run():
    check_versions()
    before = fingerprints()
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    result = unittest.TextTestRunner(resultclass=Results).run(suite)
    if not result.wasSuccessful() or not result.testsRun or len(result.passed) != result.testsRun:
        raise SystemExit("Ufullstendig prøve")
    panel = command("node", "tests/panel_trial.mjs").splitlines()
    if len(panel) != 2 or not all(s.endswith(" OK") for s in panel):
        raise SystemExit("Manglende panelbevis")
    print(*panel, sep="\n")
    bundle = package()
    if before != fingerprints():
        raise SystemExit("Kildeendring under kjøring")
    from bryggedagsassistent.sources import sources
    from test_fields import PROBES
    return {"scope": "P1a", "route_probes": PROBES, "target_not_run": sources()["p1"]["target"], "design_base": "854b15e3753fdce0329a10e0e1cb30f967584c37", "python_passed": sorted(result.passed), "panel_trial": panel,
            "temporary_archive": bundle, "sha256": before,
            "environment": {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                            "node": command("node", "--version"),
                            **{k: version(k) for k in ("jsonschema", "PyYAML", "aiohttp")}},
            "simulated": ["HA", "DOM", "clock", "process downtime", "write failures"],
            "not_covered": ["browser layout", "HA Core", "Marketplace", "real brew", "release"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    opts = parser.parse_args()
    report = run()
    if opts.write:
        REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", "utf8")
    saved = json.loads(REPORT.read_bytes())
    for key in report:
        if report[key] != saved.get(key):
            if key == "environment":
                print("Miljøet avviker:", report[key])
            else:
                raise SystemExit(f"Avvik fra registrert bevis: {key}")
    print("P1a OK: isolert start fra midlertidig arkiv", report["temporary_archive"]["sha256"])
