"""Isolated round trip to v2026.12.29. Never use real HA configuration."""
from pathlib import Path
from shutil import copytree, move
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

DOMAIN = "bryggedagsassistent"
previous, candidate = map(Path, sys.argv[1:])


def content(root):
    return {f.relative_to(root): f.read_bytes() for f in root.rglob("*") if f.is_file()}


def exercise(root, commands):
    run([sys.executable, "-IB", "-c", """
from pathlib import Path
import sys
sys.path.insert(0, str(Path.cwd() / 'code'))
from bryggedagsassistent.brew import Brew
from bryggedagsassistent.archive import SAMPLE
brew = Brew(Path.cwd() / 'data' / ('brewday' if (Path.cwd() / 'code/bryggedagsassistent/journal.py').exists() else 'lovelace'), 'Europe/Oslo', 1800000000000)
assert brew.values["status"] == "idle"
brew.run(1800000003000, 'template', SAMPLE)
assert brew.result == "Utført", brew.message
""" + commands], cwd=root, check=True)


with TemporaryDirectory() as folder:
    root = Path(folder)
    work = root / "trial"
    copytree(previous / "custom_components" / DOMAIN, work / "code" / DOMAIN)
    exercise(work, "")
    baseline = content(work)
    copytree(work, root / "backup")
    move(work / "code", root / "original-code")
    with ZipFile(candidate) as package:
        package.extractall(work / "code" / DOMAIN)
    exercise(work, """
brew.run(1800000006000, 'start')
assert brew.values['status'] == 'running'
assert (Path.cwd() / 'data/brewday/state/current_state.json').is_file()
""")
    assert content(work / "data") != content(root / "backup" / "data")
    move(work, root / "preserved")
    copytree(root / "backup", work)
    assert content(work) == baseline
    exercise(work, "")
    assert content(work) == baseline
    print("OK: isolated code and data restored, earlier version opened the original template")
