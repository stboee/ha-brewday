"""Read-only L04 checks. This module cannot create a tag or publish a release."""
import argparse
from datetime import date
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components/bryggedagsassistent"
SECTIONS = ("Før installasjon", "Nytt", "Rettet", "Data og oppgradering", "Verifikasjon og begrensninger")


def date_key(tag):
    match = re.fullmatch(r"v([0-9]{4})\.([0-9]{2})\.([0-9]{2})(?:\.([1-9][0-9]*))?", tag)
    if not match:
        raise ValueError(f"Ugyldig tagg: {tag}")
    year, month, day, revision = match.groups()
    return date(int(year), int(month), int(day)), int(revision or 0)


def sections(changelog):
    chunks = re.split(r"^## (.+)$", changelog, flags=re.M)
    if chunks[1:2] != ["Ikke utgitt"]:
        raise ValueError("Mangler «Ikke utgitt»")
    result = {}
    previous = None
    for header, body in zip(chunks[1::2], chunks[2::2], strict=True):
        if header == "Ikke utgitt" and not result:
            tag = header
        else:
            tag, _, title = header.partition(" – ")
            key = date_key(tag)
            if not title.strip() or (previous is not None and previous <= key):
                raise ValueError(f"Mangler tittel eller feil rekkefølge: {header}")
            previous = key
            parts = re.split(r"^### (.+)$", body, flags=re.M)
            if tuple(parts[1::2]) != SECTIONS or not all(p.strip() for p in parts[2::2]):
                raise ValueError(f"Ufullstendig utgivelsesnotat: {header}")
        result[tag] = body.strip()
    return result


def verify(log, manifest, engine, panel, *, tag=None, notes=None):
    if len({manifest, engine, panel}) != 1:
        raise ValueError("Versjonsavvik mellom manifest, motor og panel")
    entries = sections(log)
    if tag is None:
        draft = re.fullmatch(r"([0-9]{4}\.[0-9]{2}\.[0-9]{2})a[1-9][0-9]*", manifest)
        if draft:
            date_key("v" + draft[1])
            if not entries["Ikke utgitt"]:
                raise ValueError("Utviklingsendringer må beskrives")
            return None
        tag = "v" + manifest
    date_key(tag)
    if tag != "v" + manifest or list(entries)[1:2] != [tag]:
        raise ValueError("Tagg, versjon og nyeste avsnitt må samsvare")
    if notes is not None and notes.strip() != entries[tag]:
        raise ValueError("Utgivelsesnotatet avviker fra CHANGELOG.md")
    return entries[tag]


def check(tag=None, notes=None):
    manifest = json.loads((COMPONENT / "manifest.json").read_bytes())
    def value(filename, prefix):
        text = (COMPONENT / filename).read_text("utf8")
        line, = re.findall(r'^' + prefix + r'VERSION = "([^"]+)";?$', text, re.M)
        return line
    return verify((ROOT / "CHANGELOG.md").read_text("utf8"), manifest["version"],
                  value("contracts.py", ""), value("editor-card.js", "const "), tag=tag, notes=notes)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--tag")
    cli.add_argument("--notes", type=Path)
    args = cli.parse_args()
    if args.notes and not args.tag:
        cli.error("--notes krever --tag")
    result = check(args.tag, args.notes.read_text("utf8") if args.notes else None)
    print(result if result is not None else "Kun utviklingsversjon. Ingen utgivelse.")
