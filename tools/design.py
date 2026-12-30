"""Keep user needs navigable from both HA views and the original source IDs."""
import argparse
import json
from pathlib import Path
import re

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs"
SPEC = ROOT / "spec"
GROUPS = {
    "BRUK":"B01", "STR":"B01", "BRY":"B01, B08", "LIV":"B02, B16",
    "SLU":"B02, B16", "TL":"B08, B09", "PKT":"B10–B13", "TID":"B14, B15",
    "TPL":"B03, B04", "FAS":"B04, B05", "HEN":"B06", "RED":"B04, B07",
    "RAP":"B15, B17", "SYS":"B20, B21", "TEK":"B20", "INT":"B01, B20",
    "FEIL":"B16, B20", "NF":"B01, B20",
}
RUNTIME = {
    "ARK":"B02, B20", "CMD":"B12, B15", "DRIFT":"B20", "EDIT":"B03–B07",
    "FAS":"B08, B09", "FEIL":"B20, B21", "HA":"B01, B20", "INT":"B01, B20",
    "LOG":"B17, B21", "NF":"B01, B21", "PER":"B17, B21", "PKT":"B10–B13",
    "RAP":"B17", "RES":"B21", "SAVE":"B03", "STATE":"B02, B16", "SYS":"B20",
    "TID":"B14", "TPL":"B03–B07",
}


def catalog():
    src = yaml.safe_load((SPEC / "crosswalk.yaml").read_bytes())
    rows = src["rader"]
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplisert krav-ID")
    body = ["# Kilderegister · opprinnelige krav", "",
            "Bruk [D02](D02.md) for gjeldende brukerkrav. Hver ID åpner original ordlyd, "
            "begrunnelse og kontroll. Henvisningen i siste kolonne gjelder temaet i dagens "
            "løsning. Den er ingen godkjenning av kravet. Historiske verktøy, faner og "
            "entitetsnavn er beskrevet med opprinnelig navn.", "",
            "Sammenligningsgrunnlag fra eieren er RC1 og RC3.3.2. Begge har de samme 104 "
            "HA-ID-ene. RC1 har 174 motor-ID-er, RC3.3.2 har 184. Alle er representert i "
            "den låste referansen. En ID kan ha endret ordlyd. Se [avvik og beslutninger](D01.md).", ""]
    for doc, title in ((2, "Dashboard og rapporttilgang"), (1, "Motor, template og rapport"),
                       (0, "Leveranse og dokumentasjon"), (3, "Tidligere installasjon")):
        part = [r for r in rows if r["doc"] == doc]
        if len(part) != [20, 184, 104, 34][doc]:
            raise ValueError(f"Endret kildeomfang KRAV-0{doc}")
        url = f"https://github.com/{src['repo']}/blob/{src['commit']}/{src['docs'][doc]}"
        body += [f"## KRAV-0{doc} · {title} · {len(part)}", "",
                 "| Kilde | Opprinnelig krav | Les videre |", "|---|---|---|"]
        for r in part:
            code = r["id"]
            ref = {0:"D13", 3:"D11"}.get(doc)
            if ref is None:
                ref = (GROUPS if doc == 2 else RUNTIME)[code.split("-")[1]]
            text = r["title"].replace("|", "\\|").replace("\n", " ")
            body.append(f"| [{code}]({url}#L{r['line']}) | {text} | [{ref}]({ref if ref.startswith('D') else 'D02'}.md) |")
        body.append("")
    return "\n".join(body)


def check():
    for p in [ROOT / "README.md", ROOT / "OVERLEVERING.md", ROOT / "CHANGELOG.md", *DOC.glob("*.md")]:
        for target in re.findall(r"\]\(([^)]+)\)", p.read_text("utf8")):
            if target.startswith(("https://", "#")):
                continue
            path = (p.parent / target.split("#")[0]).resolve()
            if ROOT not in path.parents or not path.is_file():
                raise ValueError(f"{p.name}: {target}")
    for name in ("contracts.schema.json", "edition2.schema.json"):
        Draft202012Validator.check_schema(json.loads((SPEC / name).read_bytes()))
    actual = set(re.findall(r"^(?:\| |\*\*)(B\d\d) ·", (DOC / "D02.md").read_text(), re.M))
    if actual != {f"B{i:02}" for i in range(1, 22)}:
        raise ValueError("Kontroller brukerkrav og prøver i D02")
    if (DOC / "revisjon.md").read_text() != catalog():
        raise ValueError("Oppdater kilderegisteret med tools/design.py --write")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    if parser.parse_args().write:
        (DOC / "revisjon.md").write_text(catalog(), encoding="utf8")
    check()
    print("21 brukerkrav med eksempler, 342 kilder, filformater og lenker kontrollert")
