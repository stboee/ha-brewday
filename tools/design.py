"""Validate the design sources and render the Norwegian review tables. No HA required."""
import argparse
import json
import re
import sqlite3

from trial import REPORT, fingerprints
from p1 import p1_page
from storage_docs import storage_sections
from contextlib import closing
from collections import Counter
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator as Validator

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs"
SPEC = ROOT / "spec"
CHOICES = {"V": "Videreføres", "R": "Revideres", "U": "Utgår", "A": "Avklares"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_sources():
    req = yaml.safe_load((SPEC / "requirements.yaml").read_text(encoding="utf8"))
    old = yaml.safe_load((SPEC / "crosswalk.yaml").read_text(encoding="utf8"))
    schema = json.loads((SPEC / "contracts.schema.json").read_text(encoding="utf8"))
    return req, old, schema


def validate(req, old, schema):
    Validator.check_schema(schema)
    require(schema["title"].endswith(" · " + req["versjon"]), "Kontraktversjon")
    models = schema["$defs"]
    for name, model in models.items():
        require(model["x-producer"] and all(model["x-consumers"]) and model["x-consumers"], name)
        require(set(model["required"]) == set(model["properties"]), name)
        require(model["additionalProperties"] is False, name)
        for prop in model["properties"].values():
            require(prop["description"].strip(), name)
    for ref in re.findall(r'"\$ref": "(.*?)"', json.dumps(schema, ensure_ascii=False)):
        require(ref.startswith("#/$defs/") and ref[8:] in models, ref)
    rows, rules = old["rader"], req["krav"]
    require(req["versjon"] == "AP4b-1" and req["status"] == "forslag", "Ingen produktakseptanse")
    require(Counter(x["doc"] for x in rows) == {0: 20, 1: 184, 2: 104, 3: 34}, "Kildetall")
    require(len({x["id"] for x in rows}) == 342, "Kilde-ID")
    ids = {r["id"] for r in rules}
    require(len(ids) == len(rules), "Duplikatkrav")
    require({c for rule in rules for c in rule["kontrakter"]} == set(models), "Kontrakt uten krav eller omvendt")
    for row in rows:
        require(row["valg"] in CHOICES and row["grunn"].strip(), row["id"])
        require(set(row["til"]) <= ids and bool(row["til"]) == (row["valg"] != "U"), row["id"])
    record = json.loads(REPORT.read_bytes())
    require(record["target_not_run"] == yaml.safe_load((SPEC / "p1.yaml").read_bytes())["target"],
            "Prøvemål stemmer ikke med bevis")
    require(record["scope"] == "P1a" and record["sha256"] == fingerprints(),
            "Foreldet testbevis. Kjør python3 tools/trial.py --write og gjennomgå resultatet.")
    proofs = {case.rsplit(".", 1)[1] for case in record["python_passed"]}
    require(len(proofs) == len(record["python_passed"]) and len(record["panel_trial"]) == 2,
            "Manglende eller tvetydige delprøver")
    proofs.add("panel_trial")
    for rule in rules:
        key, test = rule["id"], rule["test"]
        require(re.fullmatch("[A-Z][0-9]{2}", key) and rule["trinn"] in range(1, 6), key)
        require(rule["modul"] and rule["krav"].strip(), key)
        require(not (set(rule["kontrakter"]) - models.keys()), key)
        require(rule["kontrakter"] or key.startswith("L"), key)
        require(test["id"] == "V-" + key and all(test[f].strip() for f in ("handling", "aksept", "metode")), key)
        code, cases = rule["implementasjon"], rule["bevis"]
        require("status" not in rule and isinstance(cases, list), key)
        if code is None:
            require(not cases, key)
        else:
            require(rule["trinn"] == 1 and (code.startswith("custom_components/bryggedagsassistent/")
                    or (key == "L04" and code == "tools/release_check.py"))
                    and code in record["sha256"] and cases and set(cases) <= proofs, key)
    require({"H04", "K07", "J17", "L05"} <= ids, "AP4b: manglende kontrollkrav")
    require(not any(x["valg"] == "A" for x in rows), "AP4b: uavklart kilderad")
    require("K05" in next(x["til"] for x in rows if x["id"] == "NR-CMD-011"), "Dobbelttrykk")
    require(set(models["Svar"]["properties"]["result"]["enum"]) ==
            set(models["Data"]["properties"]["outcome"]["anyOf"][0]["enum"]), "Loggutfall")
    actions = set(models["Kommando"]["properties"]["action"]["enum"])
    allowed = set(models["Visning"]["properties"]["allowed"]["items"]["enum"])
    logged = set(models["Data"]["properties"]["command"]["anyOf"][0]["enum"])
    require(actions | {"report"} == allowed and logged == allowed | {"start"}, "Handlinger")
    require("confirm" in actions and "confirm_early" not in allowed, "Én bekreftelseshandling")
    for model, prop in (("Medievalg", "url"), ("Vedleggsrad", "url"), ("Vedleggsrad", "filename")):
        require(models[model]["properties"][prop] == models["Medieoriginal"]["properties"][prop],
                f"Mediefelt avviker: {model}.{prop}")
    for key in ("action", "group"):
        require(models["Vedlikehold"]["properties"][key] == models["Tiltaksplan"]["properties"][key],
                "Vedlikehold og Tiltaksplan: " + key)


def check_reference(old, root):
    """Optional independent check against a local checkout of the pinned reference."""
    found = []
    for index, path in enumerate(old["docs"]):
        lines = (root / path).read_text(encoding="utf8").splitlines()
        for line_no, line in enumerate(lines, 1):
            match = re.match(r"^\| ([A-Z0-9-]+-\d+) \| (.*?) \| ", line)
            if match:
                found.append((match[1], index, line_no, match[2]))
    require(found == [(r["id"], r["doc"], r["line"], r["title"]) for r in old["rader"]], "Kildeavvik")
    path = root / "package/dokumentasjon" / f"KRAV-SPORBARHET-{old['tag']}.md"
    matrix = [line.split(" | ") for line in path.read_text(encoding="utf8").splitlines()
              if re.match(r"^\| [A-Z]+-.+-\d+ \|", line)]
    require([(c[0][2:], c[3]) for c in matrix] == [(i, t) for i, _, _, t in found], "Matriseavvik")


def table(headers, rows):
    def line(values):
        return "| " + " | ".join(str(v).replace("|", r"\|").replace("\n", " ") for v in values) + " |"
    return "\n".join([line(headers), line(["---"] * len(headers)), *map(line, rows)]) + "\n"

def human(prop):
    if "anyOf" in prop:
        return human(prop["anyOf"][0]) + " eller null"
    if "$ref" in prop:
        return prop["$ref"].split("/")[-1]
    if "enum" in prop:
        return ", ".join(f"`{item}`" for item in prop["enum"])
    if prop["type"] == "array":
        limit = str(prop.get("minItems", 0)) + "…n × "
        return limit + human(prop["items"]) + (" (unike)" if prop.get("uniqueItems") else "")
    labels = {"null": "kun null", "boolean": "ja/nei", "integer": "heltall", "string": "tekst"}
    details = [labels[prop["type"]]]
    for field, prefix in (("minimum", "≥"), ("maximum", "≤"), ("maxLength", "maks tegn: "), ("pattern", "mønster: ")):
        if field in prop:
            details.append(prefix + str(prop[field]))
    return " ".join(details)


def page(title, source):
    return (f"# {title}\n\n[Dokumentkart](README.md) · **AP4b-1 · til gjennomgang** · "
            f"[Datakilde](../spec/{source}) · Generert, ikke rediger tabellen direkte.\n\n")


def storage_pages(req, schema):
    """Use the executable design as the source for names, types and constraints."""
    body = page("D14a – SQLite-tabeller og nøkler", "storage.sql")
    body += ("Se [D14c](D14c.md) for hele relasjoner og [D14e](D14e.md) for feltansvar. PK viser plass i primærnøkkelen. "
             "Se SQL-kilden for fullstendige CHECK-vilkår og indekser.\n\n")
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript((SPEC / "storage.sql").read_text(encoding="utf8"))
        require(db.execute("PRAGMA foreign_keys").fetchone() == (1,), "Fremmednøkler ikke aktive")
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "Ugyldig skjema")
        require(not db.execute("PRAGMA foreign_key_check").fetchall(), "Brutt referanse")
        body += "Dataversjon: " + str(db.execute("PRAGMA user_version").fetchone()[0]) + ".\n"
        for (name,) in db.execute("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name"):
            body += f"\n## {name}\n\n"
            links = {}
            for fk, pos, parent, src, dst, _, delete, _ in db.execute(
                    "SELECT * FROM pragma_foreign_key_list(?) ORDER BY id, seq", (name,)):
                if dst is None:
                    dst, = db.execute("SELECT name FROM pragma_table_info(?) WHERE pk=?",
                                      (parent, pos + 1)).fetchone()
                links.setdefault(src, []).append(f"FK{fk + 1}: {parent}.{dst} · {delete}")
            body += table(["Felt", "Type", "Null tillatt", "PK", "Standard", "Referanse · ved sletting"], [
                (f"`{col}`", typ, "Nei" if mandatory or pk else "Ja", pk or "–",
                 default if default is not None else "–", "; ".join(links.get(col, [])) or "–")
                for _, col, typ, mandatory, default, pk, _ in
                db.execute("SELECT * FROM pragma_table_xinfo(?) ORDER BY cid", (name,))])
            for kind, key in db.execute("SELECT type,name FROM sqlite_schema WHERE tbl_name=? "
                                        "AND type!='table' AND sql IS NOT NULL ORDER BY type,name", (name,)):
                label = {"index": "Indeks", "trigger": "Utløser"}[kind]
                body += f"\n- {label}: `{key}`\n"
        parts = storage_sections(db, SPEC, req, schema, page, table)
    return {"D14a": body, **parts}


def render(req, old, schema):
    pages = {}
    rows, rules = old["rader"], req["krav"]
    req_names = {}
    for tech, name, title in [(False, "D02", "Funksjonelle krav"), (True, "D03", "Tekniske krav")]:
        content = page(f"{name} – {title}", "requirements.yaml")
        content += ("P1–P5 angir første planlagte byggetrinn. Se [P1-utvalget](D08a.md) for delprøver og senere akseptanse. "
                    "Se [tilhørende testplan](D10.md) og [feltdefinisjoner](D06.md).\n\n")
        for module in dict.fromkeys(r["modul"] for r in rules if (r["id"][0] in "JKAL") == tech):
            subset = [r for r in rules if r["modul"] == module and (r["id"][0] in "JKAL") == tech]
            content += f"## {module}\n\n"
            content += table(["Krav", "Fra", "Forventet oppførsel", "Kontrakt i D06"], [
                (r["id"], "P" + str(r["trinn"]), r["krav"], ", ".join(r["kontrakter"]) or "Pakke")
                for r in subset]) + "\n"
            for r in subset:
                req_names[r["id"]] = name
        pages[name] = content.strip() + "\n"
    content = page("D10 – Verifikasjon og akseptanse", "requirements.yaml")
    result = json.loads(REPORT.read_bytes())
    test_files = {case.rsplit(".", 1)[1]: case.split(".")[0] + ".py" for case in result["python_passed"]}
    test_files["panel_trial"] = "panel_trial.mjs"
    traced = sum(bool(rule["bevis"]) for rule in rules)
    content += (f"{len(rules)} krav og like mange planlagte hovedprøver. **Ingen produktakseptanse.** "
                f"{traced} krav har minst én delprøve i P1 eller Lovelace. En delprøve viser bare det konkrete "
                "tilfellet i [kjøringen](../tests/p1a-result.json), ikke at hele V-prøven består. "
                "Se [avgrensninger](D13.md), [P1-utvalg](D08a.md) og [prøveplan](akseptanse.md).\n\n")
    for module in dict.fromkeys(r["modul"] for r in rules):
        content += f"## {module}\n\n"
        group = []
        for r in rules:
            if r["modul"] != module:
                continue
            key, test = r["id"], r["test"]
            orig = ", ".join(x["id"] for x in rows if key in x["til"]) or "Nytt"
            proof = "Åpen / ingen delprøve registrert"
            if r["bevis"]:
                links = []
                for name in r["bevis"]:
                    path = test_files[name]
                    links.append(f"[{name}](../tests/{path})")
                proof = f"[Delprøve](../{r['implementasjon']}): " + ", ".join(links)
            group.append((f"[{key}]({req_names[key]}.md) · {orig}", test["id"] + " · " + test["metode"],
                          test["handling"], test["aksept"], proof))
        content += table(["Krav · opphav", "Planlagt test", "Prøve", "Bestått når", "Kode / bevis"], group) + "\n"
    pages["D10"] = content.strip() + "\n"
    content = page("D06 – Datamodell og modulkontrakter", "contracts.schema.json")
    content += ("Alle nøkler er påkrevd, også ved tillatt null. Se [fraværsreglene](D17a.md). Ukjente felt avvises. Tall er ikke tekst. "
                "Hver kontrakt arver retning fra overskriften. Velg navngitt definisjon under `$defs`, "
                "ikke hele roten. Tabellen viser feltene, mens betingede krav i skjemaet og "
                "[reglene i D05](D05.md) må leses sammen. [P1-operasjoner](D08a.md) · [Tidsregler](D07.md) · "
                "[lagring og vedlikehold](D14.md) · [medier](D15.md).\n\n")
    for name, model in schema["$defs"].items():
        content += f"## {name}\n\n**{model['x-producer']} → {', '.join(model['x-consumers'])}**. {model['description']}\n\n"
        content += table(["Felt", "Type/grense", "Betydning"], [
            (f"`{key}`", human(p), p["description"]) for key, p in model["properties"].items()]) + "\n"
    pages["D06"] = content.strip() + "\n"

    counts = Counter(r["valg"] for r in rows)
    content = page("Kravrevisjon – gammel til ny", "crosswalk.yaml")
    content += ("Kilde: " + old["repo"] + " @ " + old["commit"] + ". Klikk en ID for opprinnelig kontrolltekst. "
                "V gjelder behovet, ikke gammelt programnavn. R kan slå sammen flere behov. "
                "U betyr at mekanismen ikke skal bygges. A krever beslutning. Ny ID peker til [testplanen](D10.md).\n\n")
    content += table(["Kilde", *CHOICES.values(), "Sum"], [
        (f"KRAV-0{i}", *(sum(r["doc"] == i and r["valg"] == v for r in rows) for v in CHOICES),
         sum(r["doc"] == i for r in rows)) for i in range(4)
    ] + [("Alle", *(counts[v] for v in CHOICES), len(rows))])
    for index, path in enumerate(old["docs"]):
        url = f"https://github.com/{old['repo']}/blob/{old['commit']}/{path}?plain=1"
        content += f"\n## KRAV-0{index}\n\n"
        content += table(["Kilde", "Tidligere krav", "Valg", "Nytt", "Begrunnelse"], [
            (f"[{x['id']}]({url}#L{x['line']})", x["title"], x["valg"], ", ".join(x["til"]) or "–", x["grunn"])
            for x in rows if x["doc"] == index])
    pages["revisjon"] = content
    p1 = yaml.safe_load((SPEC / "p1.yaml").read_text(encoding="utf8"))
    pages["D08a"] = p1_page(p1, req, schema, page, table)
    probes = result["route_probes"]
    require("test_route_effects" in test_files and set(probes) == {r[0] for r in p1["routes"]},
            "Ingen feltprøve eller avvik mellom prøver og P1-operasjoner")
    pages["D08a"] += (
        "\n## Observerte svar i P1a\n\n"
        "[Feltprøven](../tests/test_fields.py) sender gyldige meldinger til "
        "[tjenesten](../custom_components/bryggedagsassistent/service.py) og leser feltene nedenfor. "
        "Tall i stien er listeindekser fra 0, −1 betyr siste element. "
        "Dette er stikkprøver, ikke bevis for samtlige felt, HA-transport eller visning. "
        "[Kjøring](../tests/p1a-result.json) · [Begrensninger](D13.md)\n\n")
    pages["D08a"] += table(["Operasjon", "Valgt inndatafelt", "Prøvd svarfelt", "Observasjon"],
                            [(op, *probes[op]) for op, *_ in p1["routes"]])
    pages.update(storage_pages(req, schema))
    return {DOC / (name + ".md"): body for name, body in pages.items()}


def check_links():
    for file in [ROOT / "CHANGELOG.md", ROOT / "README.md", ROOT / "OVERLEVERING.md", *DOC.glob("*.md")]:
        for target in re.findall(r"\]\(([^)]+)\)", file.read_text(encoding="utf8")):
            if not target.startswith("https://"):
                path = (file.parent / target.split("#")[0]).resolve()
                require(ROOT in path.parents and path.is_file(), f"{file}: {target}")


def check_plan(req, text):
    rows = re.findall(r"^\| (?:\*\*)?(\d+)(?:\*\*)? \|", text, re.M)
    require(rows == [str(i) for i in range(1, 13)], "Overlevering: mangler trinn eller feil orden")
    require(req["versjon"] in text and f"{len(req['krav'])} krav" in text, "Overlevering: foreldet status")
    require("Neste forslag" in text and "[D13]" in text, "Overlevering: neste aktivitet eller bevis mangler")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    sources = read_sources()
    validate(*sources)
    check_plan(sources[0], (ROOT / "OVERLEVERING.md").read_text(encoding="utf8"))
    if args.reference:
        check_reference(sources[1], args.reference)
    for file, body in render(*sources).items():
        if args.write:
            file.write_text(body, encoding="utf8")
        require(file.read_bytes() == body.encode(), f"Utdatert: {file}")
    check_links()
    print("Design OK:", len(sources[1]["rader"]), "kilder,", len(sources[0]["krav"]),
          "forslag,", len(sources[2]["$defs"]), "kontrakter. Produktakseptanse står åpen.")


if __name__ == "__main__":
    main()
