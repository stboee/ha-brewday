"""Build an installable domain-root ZIP; no installation and no publishing."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo

from release_check import COMPONENT, ROOT, check
from sources import generate, sources

DOMAIN = COMPONENT.name
ASSET = DOMAIN + ".zip"
NAMES = {"__init__.py", "config_flow.py", "contracts.py",
         "archive.py", "journal.py", "bundles.py", "workspace.py", "versions.py", "library.js", "library.css", "media.js", "workspace.js", "workspace.html", "brew.py", "button.py", "dashboard.py", "editor.py", "editor_api.py", "template_library.py",
         "editor-card.js", "template-editor.js", "template-editor.html", "entity.py", "number.py",
         "report.py", "select.py", "sensor.py", "text.py", "timeline.py", "entities.json",
         "dashboard.yaml", "referansetemplate-2026-09-26-IPL-schema-1.0.json",
         "plans.py", "runtime.json",
         "manifest.json", "translations/en.json", "translations/nb.json",
         "brand/icon.png", "brand/icon@2x.png"}


def digest(data):
    return sha256(data).hexdigest()


def inputs():
    check()
    target = sources()["settings"]
    metadata = json.loads((ROOT / "hacs.json").read_bytes())
    manifest = json.loads((COMPONENT / "manifest.json").read_bytes())
    if metadata != dict(name=manifest["name"], zip_release=True, filename=ASSET,
                        homeassistant=target["target"]["core"], hide_default_branch=True):
        raise ValueError("Avvik i hacs.json")
    if (manifest["domain"] != target["domain"] or target["domain"] != DOMAIN or
            not manifest["config_flow"] or not manifest["single_config_entry"]):
        raise ValueError("Ulik identitet eller manglende konfigurasjonsflyt")
    files = {name: (COMPONENT / name).read_bytes() for name in NAMES}
    for name in ("LICENSE", "NOTICE"):
        files[name] = (ROOT / name).read_bytes()
    if (b"GNU AFFERO GENERAL PUBLIC LICENSE" not in files["LICENSE"][:150] or
            b"SPDX-License-Identifier: AGPL-3.0-only" not in files["NOTICE"]):
        raise ValueError("Mangler AGPLv3 eller lisensmerknader")
    if files["runtime.json"] != generate():
        raise ValueError("Datakontrakten har endret seg")
    for name, size in (("brand/icon.png", 256), ("brand/icon@2x.png", 512)):
        png = files[name]
        if not png.startswith(bytes.fromhex("89504e470d0a1a0a")) or png[16:24] != size.to_bytes(4, "big") * 2:
            raise ValueError("Ugyldig integrasjonsikon " + name)
    if json.loads(files["translations/en.json"]) != json.loads((COMPONENT / "strings.json").read_bytes()):
        raise ValueError("Ulik engelsk oversettelse")
    for lang in ("en", "nb"):
        translation = json.loads(files[f"translations/{lang}.json"])
        flow = translation["config"]
        if not (translation["title"] == flow["step"]["user"]["title"] == manifest["name"]):
            raise ValueError("Ulikt visningsnavn")
        if not flow["step"]["user"]["description"] or not flow["abort"]["already_configured"]:
            raise ValueError("Ufullstendige oversettelser")
    return files


def archive(files):
    output = BytesIO()
    with ZipFile(output, "w") as package:
        for name, data in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            package.writestr(info, data)
    return output.getvalue()


def verify(data, files):
    with ZipFile(BytesIO(data)) as package:
        if package.namelist() != sorted(files):
            raise ValueError("Feil filsett eller katalogstruktur")
        for name, expected in files.items():
            if package.read(name) != expected:
                raise ValueError("Avvik i " + name)
    if archive(files) != data:
        raise ValueError("Ikke reproduserbar ZIP")


def build(output, commit):
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("Oppgi kildecommit")
    files = inputs()
    data = archive(files)
    verify(data, files)
    record = json.loads((ROOT / "tests/archive-result.json").read_bytes())
    if record["temporary_archive"]["sha256"] != digest(data):
        raise ValueError("Feil arkiv i testbevis")
    meta = json.loads(files["manifest.json"])
    project = {p.relative_to(ROOT).as_posix(): p.read_bytes() for folder in ("spec", "docs", "tools", "tests")
               for p in (ROOT / folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts
               and p.suffix in {".py", ".json", ".jsonl", ".yaml", ".md", ".html", ".js", ".cjs", ".mjs", ".svg", ".txt"}}
    for name in ("LICENSE", "NOTICE", "README.md", "CHANGELOG.md", "OVERLEVERING.md", "hacs.json",
                 "docs/screenshots/utgave-2.png", "docs/screenshots/brew-day.png", "docs/screenshots/timer.png",
                 ".github/workflows/verify.yml"):
        project[name] = (ROOT / name).read_bytes()
    for name in sorted(NAMES | {"strings.json"}):
        project[f"custom_components/{DOMAIN}/{name}"] = (COMPONENT / name).read_bytes()
    for name in ("docs/README.md", "docs/D01.md", "docs/D02.md", "docs/D11.md", "docs/D13.md",
                 "docs/D18.md", "docs/plan-og-kontroller.html", "docs/provematrise.md", "docs/revisjon.md",
                 "docs/kilder/README.md", "spec/akseptanse.yaml", "spec/kravlogg.jsonl", "spec/kilder.json",
                 *json.loads((ROOT / "spec/kilder.json").read_bytes())):
        if name not in project:
            raise ValueError("Mangler " + name)
    docs = archive(project)
    verify(docs, project)
    version = meta["version"]
    package_name = f"ha-brewday-{version}-project.zip"
    manifest = dict(version=version, commit=commit, domain=DOMAIN, target=sources()["settings"]["target"],
                    requirements=meta["requirements"], template_schema="1.0",
                    files={k: digest(v) for k, v in sorted(project.items())},
                    archives={ASSET: digest(data), package_name: digest(docs)})
    output.mkdir(parents=True, exist_ok=True)
    for name, content in ((ASSET, data), (package_name, docs),
                          ("build.json", (json.dumps(manifest, indent=2) + "\n").encode())):
        with (output / name).open("xb") as handle:
            handle.write(content)
    print(version, commit, ASSET, digest(data))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--commit", required=True)
    args = cli.parse_args()
    build(args.out, args.commit)
