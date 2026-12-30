"""Exercise the native dashboard and verify the exact deployment archive offline."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from package import ASSET, ROOT, archive, inputs, verify


def main():
    run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"], cwd=ROOT, check=True)
    files = inputs()
    data = archive(files)
    verify(data, files)
    with TemporaryDirectory() as directory:
        path = Path(directory) / ASSET
        path.write_bytes(data)
        with ZipFile(path) as z:
            z.extractall(Path(directory) / "bryggedagsassistent")
        run([sys.executable, "-B", "-I", "-c", """
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from bryggedagsassistent.brew import Brew
from bryggedagsassistent.archive import SAMPLE
root = Path.cwd() / "disposable"
now = 1800000000000
brew = Brew(root, "Europe/Oslo", now)
for cmd, value in [("template", SAMPLE), ("start", None), ("neste_fase", None)]:
    now += 3000
    brew.run(now, cmd, value)
    assert brew.result == "Utført", brew.message
assert Brew(root, "Europe/Oslo", now + 1000).values["aktiv_fase"] == "Innmesk"
"""], cwd=directory, check=True)
    actual = {"temporary_archive": {"sha256": sha256(data).hexdigest()}}
    proof = ROOT / "tests/archive-result.json"
    if sys.argv[1:] == ["--write"]:
        proof.write_text(json.dumps(actual, indent=2) + "\n", encoding="utf8")
    if json.loads(proof.read_bytes()) != actual:
        raise ValueError("Kjør python -B tools/trial.py --write og vurder det endrede arkivet.")
    print("Archive and restart verified", actual)


if __name__ == "__main__":
    main()
