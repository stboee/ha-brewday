"""Keep the wording in D02. Bind it to source IDs, evidence and explicitly reviewed changes."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOC, SPEC = ROOT / "docs", ROOT / "spec"
HISTORY = SPEC / "kravlogg.jsonl"
METHOD = re.compile(r"test_[a-z_0-9]+\.\w+\.test_\w+")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sources():
    frozen = json.loads((SPEC / "kilder.json").read_bytes())
    expected = {"spec/crosswalk.yaml", "spec/requirements.yaml", "docs/kilder/LICENSE.txt",
                *(f"docs/kilder/KRAV-0{i}.md" for i in range(4))}
    need(set(frozen) == expected, "Ufullstendig liste over bevarte kildefiler")
    for path, digest in frozen.items():
        data = (ROOT / path).read_bytes().replace(b"\r\n", b"\n")
        need(sha256(data).hexdigest() == digest, f"Endret historisk kilde: {path}")
    src = yaml.safe_load((SPEC / "crosswalk.yaml").read_bytes())
    originals = [(DOC / f"kilder/KRAV-0{i}.md").read_text("utf8").splitlines() for i in range(4)]
    for item in src["rader"]:
        key = item["id"]
        line = originals[item["doc"]][item["line"] - 1]
        need(line.split("|")[1].strip() == key, f"Feil kildehenvisning: {key}")
    return src


def blocks(text):
    """A table row or a whole bold-ID section, including its symbol table and examples."""
    blocks = {}
    current = None
    for line in text.splitlines():
        match = re.match(r"^(\| |\*\*)(B\d{2,}) · (.+)", line)
        if match:
            kind, code, content = match.groups()
            need(code not in blocks, f"Duplisert krav i D02: {code}")
            if kind == "| ":
                fields = content.split("|")
                need(len(fields) >= 4 and all(s.strip() for s in fields[:3]),
                     f"{code} mangler kilde, kravtekst eller akseptanseprøve")
            blocks[code] = [line]
            current = code if kind == "**" else None
        elif line.startswith("#"):
            current = None
        elif current:
            blocks[current].append(line)
    return {k: "\n".join(lines).strip() for k, lines in blocks.items()}


def validate(rows, text, ids):
    sections = blocks(text)
    codes = [r["id"] for r in rows]
    need(len(codes) == len(set(codes)), "Duplisert ID i akseptanse.yaml")
    need(set(codes) == set(sections), f"Ulikt kravsett i D02 og akseptanse.yaml: {set(codes)^set(sections)}")
    fingerprints = {}
    groups = {}
    for row in rows:
        code = row["id"]
        need(set(row) <= {"id", "navn", "rest", "kilder", "test", "modell"}, f"{code}: ukjent felt")
        for field in ("navn", "rest"):
            need(isinstance(row.get(field), str) and row[field].strip(), f"{code}: mangler {field}")
        refs = row.get("kilder")
        need(isinstance(refs, list) and len(set(refs)) == len(refs) and set(refs) <= ids,
             f"{code}: ukjent eller gjentatt kilde")
        for level in ("test", "modell"):
            tests = row.get(level, [])
            need(isinstance(tests, list) and len(tests) == len(set(tests)), f"{code}: feil i {level}")
            for name in tests:
                need(METHOD.fullmatch(name), f"{code}: ugyldig testnavn {name}")
                need(groups.setdefault(name, level) == level, f"{code}: motstridende prøvetype for {name}")
        data = json.dumps([sections[code], row], sort_keys=True, ensure_ascii=False)
        fingerprints[code] = sha256(data.encode()).hexdigest()
    return fingerprints


def register():
    src = sources()
    rows = yaml.safe_load((SPEC / "akseptanse.yaml").read_bytes())
    fingerprints = validate(rows, (DOC / "D02.md").read_text("utf8"), {r["id"] for r in src["rader"]})
    baseline = {f"B{i:02}" for i in range(1, 22)}
    need(baseline <= fingerprints.keys(), f"Manglende opprinnelig brukerkrav: {baseline - fingerprints.keys()}")
    for name in ("D01", "D18"):
        fingerprints[name] = sha256((DOC / f"{name}.md").read_text("utf8").encode()).hexdigest()
    return src, rows, fingerprints


def changes(now, lines):
    old = {}
    for line in lines:
        item = json.loads(line)
        code = item["id"]
        date.fromisoformat(item["dato"])
        need(item["grunn"].strip() and item["forrige"] == old.get(code),
             f"{code}: manglende begrunnelse eller brudd i kravloggen")
        old[code] = item["sha256"]
    need(not old.keys() - now.keys(), f"Fjernet fra kravgrunnlaget: {sorted(old.keys()-now.keys())}")
    return {code: old.get(code) for code, digest in now.items() if old.get(code) != digest}


def review(now, record=(), reason=""):
    diff = changes(now, HISTORY.read_text("utf8").splitlines())
    if record:
        need(set(record) == set(diff) and len(record) == len(diff) and reason.strip(),
             f"Oppgi bare endrede ID-er {sorted(diff)} og begrunn med --reason")
        with HISTORY.open("a", encoding="utf8", newline="\n") as log:
            for code, previous in diff.items():
                entry = dict(id=code, dato=date.today().isoformat(), grunn=reason.strip(),
                             forrige=previous, sha256=now[code])
                log.write(json.dumps(entry, ensure_ascii=False) + "\n")
    else:
        need(not diff, f"Uregistrert endring i {sorted(diff)}. Vurder endringen før --record og --reason.")


def tests(row):
    return row.get("test", []) + row.get("modell", [])


def obligations(rows):
    result = {}
    for row in rows:
        for name in tests(row):
            result.setdefault(name, []).append(row["id"])
    return result


def matrix(rows):
    parts = ["# Hvilke deler av kravene prøves?", "",
             "Generert fra [prøvekoblingene](../spec/akseptanse.yaml). Les [kravteksten](D02.md) først. "
             "Dette er en plan. Faktiske resultater for hver revisjon står i [GitHub Actions]"
             "(https://github.com/stboee/ha-brewday/actions/workflows/verify.yml).", "",
             "**Produkt** betyr en avgrenset prøve av levert kode eller kort. **Modell** gjelder kun "
             "et skjema eller en forsøksmodell. **Åpen** betyr at ingen delprøve er koblet til. "
             "Siste kolonne må følges opp også etter grønt bygg.", "",
             "| ID | Operatøroppgave | Prøver | Gjenstår å kontrollere |", "|---|---|---|---|"]
    for row in rows:
        links = []
        for kind, label in (("test", "Produkt"), ("modell", "Modell")):
            for key in row.get(kind, []):
                module, _, name = key.split(".")
                paths = [p for p in ("tests", "tools") if (ROOT / p / f"{module}.py").is_file()]
                need(len(paths) == 1, f"{key}: manglende eller tvetydig testmodul")
                folder = paths[0]
                links.append(f"{label} · [{name}](../{folder}/{module}.py)")
        checks = " · ".join(links) or "Åpen"
        parts.append(f"| {row['id']} | {row['navn']} | {checks} | {row['rest']} |")
    parts.extend(["", "## Bakgrunn for hvert krav", "",
                  "Dette er utvalgte forbindelser til [kilderegisteret](revisjon.md). "
                  "Eldre ordlyd kan være erstattet ved senere [beslutninger](D01.md).",
                  "", "| ID | Kilder fra den opprinnelige løsningen |", "|---|---|"])
    for row in rows:
        origins = ", ".join(row["kilder"]) or "Ny funksjon i utgave 2"
        parts.append(f"| {row['id']} | {origins} |")
    return "\n".join(parts) + "\n"
