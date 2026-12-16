"""Offline rollback rehearsal. No HA, real data or outside database paths accepted."""
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

DOMAIN = "bryggedagsassistent"
HERE = Path(__file__).resolve().parent
# SHA-256 of the actual temporary bundle from 55d9804 (before Marketplace packaging).
KNOWN_A = "b8691208637722543f410b0b797eb7f0e78c4453a082c28ffe6c38f422aaf8f5"


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def baseline(source, output):
    root = source / "prototype"
    assert not (source / "custom_components").exists()
    sys.path.insert(0, str(root))
    from bryggedagsassistent.contracts import encode
    from bryggedagsassistent.sources import sources

    code = root / DOMAIN
    data = {p.name: p.read_bytes() for p in code.glob("*.py") if p.name != "sources.py"}
    for name in ("manifest.json", "translations/en.json", "translations/nb.json", "panel.js"):
        data[name] = (code / name).read_bytes()
    data["runtime.json"] = encode(sources())
    with ZipFile(output, "x") as z:
        for key in sorted(data):
            z.writestr(ZipInfo(key), data[key])
    assert sha(output) == KNOWN_A


def probe(root, archive, name, db=None):
    place = root / name
    with ZipFile(archive) as z:
        z.extractall(place / DOMAIN)
    store = place / "trial.sqlite"
    if db:
        copyfile(db, store)
        assert sha(db) == sha(store)
    result = run([sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--probe"],
                 cwd=place, check=True, capture_output=False, timeout=45)
    assert result.returncode == 0
    return store, json.loads((place / "observed.json").read_bytes())


def isolated():
    # Called only in the fresh disposable directory created by probe().
    base = Path.cwd()
    sys.path.insert(0, str(base))
    from bryggedagsassistent.service import Service
    from bryggedagsassistent.contracts import VERSION
    assert Path(sys.modules[Service.__module__].__file__).resolve().parent == base / DOMAIN
    assert VERSION == json.loads((base / DOMAIN / "manifest.json").read_bytes())["version"]
    db = base / "trial.sqlite"
    create = base.name == "A"
    service = Service(db, create=create)
    try:
        def call(op, data=None):
            return service.call("probe", "operator", True, op, data)
        assert call("hello", dict(api=1, panel_version=VERSION))["compatible"]
        assert call("inspect")["gate"] == dict(owner="free", activity="idle")
        if create:
            plan = call("import", (HERE / "ipl-1.0.json").read_bytes())["candidate"]
            call("publish", dict(operation="import", name="IPL", request_id="pub",
                                template_id=None, base_revision=None, candidate=plan))
        if base.name in ("A", "B"):
            tid = call("plans")[0]["template_id"]
            start = call("start", dict(template_id=tid, template_revision=1,
                                      request_id="start_" + base.name, draft_choice="clean"))
            assert start["receipt"]["result"] == "applied"
            active = service.current
            result = call("command", dict(action="end", request_id="end_" + base.name,
                          session_id=active.sid, phase_id=active.pid, revision=active.revision, attempt=1,
                          point_id=None, note=None, confirmed=True, photos=[]))
            assert result["result"] == "applied"
        assert call("inspect")["gate"] == dict(owner="free", activity="idle")
        history = {s["session_id"]: call("history", dict(session_id=s["session_id"])) for s in call("archive")}
        observed = dict(version=VERSION, plans=call("plans"), history=history)
    finally:
        service.close()
    with (base / "observed.json").open("x") as output:
        json.dump(observed, output)


def exercise(reference, candidate):
    assert sha(candidate) == json.loads((HERE / "p1a-result.json").read_bytes())["temporary_archive"]["sha256"]
    with TemporaryDirectory() as work:
        folder = Path(work)
        a = folder / "A.zip"
        baseline(reference, a)
        original, first = probe(folder, a, "A")
        frozen = sha(original)
        later, second = probe(folder, candidate, "B", original)
        before = sha(later)
        assert first["version"] != second["version"]
        assert len(first["history"]) == 1 and len(second["history"]) == 2
        sid = next(iter(first["history"]))
        assert first["history"][sid] == second["history"][sid]
        assert first["plans"] == second["plans"]
        _, returned = probe(folder, a, "returned", original)
        assert first == returned and sha(original) == frozen and sha(later) == before
        print("OK: A → B → A", first["version"], second["version"], returned["version"],
              "sessions 1 → 2 → 1; identical A history, both databases preserved")


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1:] == ["--probe"]:
        isolated()
    else:
        exercise(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
