"""Keep user needs navigable from both HA views and the original source IDs."""
import argparse
import json
from pathlib import Path
import re

from traceability import matrix, register, review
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


def catalog(src, links):
    direct = {}
    for item in links:
        for key in item["kilder"]:
            direct.setdefault(key, []).append(item["id"])
    rows = src["rader"]
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplisert krav-ID")
    body = ["# Kilderegister · opprinnelige krav", "",
            "Se [D02](D02.md), [prøvematrise](provematrise.md) og [lokale originaler](kilder/README.md). Hver ID åpner original ordlyd, "
            "begrunnelse og kontroll på GitHub. B-numre uten prefiks er valgte kilder for brukerkrav. "
            "Tema betyr kun en bred faglig henvisning til dagens "
            "løsning. En henvisning innebærer ingen godkjenning. Historiske verktøy, faner og "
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
        body += [f"## KRAV-0{doc} · {title} · {len(part)}", "", f"[Les originalen lokalt](kilder/KRAV-0{doc}.md)", "",
                 "| Kilde | Opprinnelig krav | Les videre |", "|---|---|---|"]
        for r in part:
            code = r["id"]
            ref = {0:"D13", 3:"D11"}.get(doc)
            if ref is None:
                ref = "Tema " + (GROUPS if doc == 2 else RUNTIME)[code.split("-")[1]]
            if code in direct:
                ref = ", ".join(direct[code])
            text = r["title"].replace("|", "\\|").replace("\n", " ")
            body.append(f"| [{code}]({url}#L{r['line']}) | {text} | [{ref}]({ref if ref.startswith('D') else 'D02'}.md) |")
        body.append("")
    return "\n".join(body)


def check(write=False, record=(), reason=""):
    src, rows, marks = register()
    generated = {"revisjon.md": catalog(src, rows), "provematrise.md": matrix(rows)}
    if write:
        for name, content in generated.items():
            (DOC / name).write_text(content, encoding="utf8")
    for name, content in generated.items():
        if (DOC / name).read_text("utf8") != content:
            raise ValueError(f"{name} er utdatert. Kjør python -B tools/design.py --write")
    for p in [ROOT / "README.md", ROOT / "OVERLEVERING.md", ROOT / "CHANGELOG.md", *DOC.glob("*.md"), DOC / "kilder/README.md"]:
        for target in re.findall(r"\]\(([^)]+)\)", p.read_text("utf8")):
            if target.startswith(("https://", "#")):
                continue
            path = (p.parent / target.split("#")[0]).resolve()
            if ROOT not in path.parents or not path.is_file():
                raise ValueError(f"{p.name}: {target}")
    for name in ("contracts.schema.json", "edition2.schema.json"):
        Draft202012Validator.check_schema(json.loads((SPEC / name).read_bytes()))
    review(marks, record, reason)
    print(f"{len(rows)} brukerkrav og {len(src['rader'])} kilder. Formater, prøvekoblinger og dokumenter kontrollert.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--record", nargs="+", default=[])
    parser.add_argument("--reason", default="")
    args = parser.parse_args()
    check(args.write, args.record, args.reason)
