"""Derive relational design docs from SQLite metadata, field annotations and reviewed rules."""
import re
from collections import defaultdict
import yaml

from controls import control_pages, ensure, read_controls


def catalog(db, sql, rules):
    """Read annotated ownership and descriptions. Require exact coverage, even for new fields."""
    code = re.sub(r"--[^\n]*", "", sql)
    ensure(not re.search(r"\b(?:json\w*|xml|any|payload|serialized|key_value|attributes|metadata|"
                         r"dict|properties|config_blob|data_json|extra_data)\b|->", code, re.I), "Dokumentfelt")
    names = {n for n, in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
    cols = {}
    for meta, name, body in re.findall(r"^-- @ (.+)\nCREATE TABLE (\w+) \(\n([\s\S]*?)\n\) STRICT;", sql, re.M):
        domain, writer, reader, ids, purpose = [f.strip() for f in meta.split("|")]
        ensure(writer and reader and purpose and ids and set(ids.split()) <= rules, name)
        desc = dict(re.findall(r"^    (\w+) (?:TEXT|INTEGER|BLOB)\b.*? -- (.+)$", body, re.M))
        fields = {r[1]: r[2] for r in db.execute("SELECT * FROM pragma_table_xinfo(?) ORDER BY cid", (name,))}
        ensure(list(fields) == list(desc) and all(x.strip() for x in desc.values()), "Feltdokumentasjon: " + name)
        ensure(all(k in ("INTEGER", "TEXT", "BLOB") for k in fields.values()), name)
        ensure("key" not in fields or "value" not in fields, "Generisk nøkkel/verdi")
        cols[name] = (domain, writer, reader, ids, purpose, desc)
    ensure(set(cols) == names, "Tabell uten dokumentasjon")
    blobs = [(n, c) for n in names for c, in db.execute(
        "SELECT name FROM pragma_table_xinfo(?) WHERE type='BLOB'", (n,))]
    ensure(set(blobs) == {("reports", "html"), ("media_revisions", "content")},
           "Kun rapport-HTML og lokale originaler kan lagres som BLOB")
    return cols


def references(db, cols):
    result = []
    for name in cols:
        links = defaultdict(list)
        for fk, _, parent, src, dst, _, delete, _ in db.execute(
                "SELECT * FROM pragma_foreign_key_list(?) ORDER BY id, seq", (name,)):
            links[(fk, parent, delete)].append((src, dst))
        for (num, parent, delete), pairs in links.items():
            origin, dest = zip(*pairs)
            if dest[0] is None:
                dest = tuple(c for c, in db.execute(
                    "SELECT name FROM pragma_table_info(?) WHERE pk>0 ORDER BY pk", (parent,)))
            ensure(len(origin) == len(dest) and set(dest) <= cols[parent][-1].keys(), parent)
            result.append((name, num + 1, parent, ", ".join(origin), ", ".join(dest), delete))
    return result


def storage_sections(db, spec, req, schema, page, table):
    rules = {r["id"] for r in req["krav"]}
    sql = (spec / "storage.sql").read_text(encoding="utf8")
    cols = catalog(db, sql, rules)
    links = references(db, cols)
    cfg = yaml.safe_load((spec / "storage-rules.yaml").read_text(encoding="utf8"))
    ensure(cfg["version"] == req["versjon"], "Regelversjon")
    ensure(set(cfg["tables"]) == set(cols), "Tabell uten regel")
    for name, data in cols.items():
        ensure(cfg["tables"][name].split() == list(data[-1]), "Endret feltliste: " + name)
    for group in ("policies", "transactions"):
        for title, ids, rule in cfg[group]:
            ensure(title and rule and set(ids.split()) <= rules, title)
    ensure(set(cfg["tests"]) == {rule[0] for rule in cfg["policies"] + cfg["transactions"]}, "Prøvekart")
    test_source = (spec.parent / "tools/test_storage.py").read_text(encoding="utf8")
    for cases in cfg["tests"].values():
        ensure(cases.split() and all(test.startswith("test_") and "def "+test+"(" in test_source
                   for test in cases.split()), "Ukjent designprøve: " + cases)
    for model, prop, name, col in cfg["enums"]:
        field = schema["$defs"][model]["properties"][prop]
        expected = set(field.get("anyOf", [field])[0]["enum"])
        ddl = db.execute("SELECT sql FROM sqlite_schema WHERE name=?", (name,)).fetchone()[0]
        matched = re.search(r"\b" + col + r" IN \(([^)]+)\)", ddl)
        ensure(matched and set(re.findall(r"'([^']+)'", matched[1])) == expected, name + "." + col)
    b = page("D14b – Relasjoner", "storage.sql")
    b += ("Hver linje viser en fremmednøkkel. Kardinalitet viser nøkkelgrenser; tilleggskrav i D14c kan stramme inn. Diagrammene grupperes etter tabellen som "
          "har fremmednøkkelen. [D14c](D14c.md) viser koblingsfelt og slettingsregler. "
          "Frittstående tabeller har ingen påtvungne koblinger.\n")
    for domain in dict.fromkeys(v[0] for v in cols.values()):
        b += f"\n## {domain}\n\n"
        b += "\n".join(["```mermaid", "erDiagram"])
        included = set()
        for name, _, parent, src, _, _ in links:
            if cols[name][0] != domain:
                continue
            meta = {r[1]: r for r in db.execute("SELECT * FROM pragma_table_info(?)", (name,))}
            source = set(src.split(", "))
            keys = [{x for x, v in meta.items() if v[5]}]
            keys.extend({r[2] for r in db.execute("SELECT * FROM pragma_index_info(?)", (idx[1],))}
                        for idx in db.execute("SELECT * FROM pragma_index_list(?)", (name,)) if idx[3] == "u")
            single = any(key and key <= source for key in keys)
            left = "|o" if any(not meta[c][3] and not meta[c][5] for c in source) else "||"
            b += f'\n    {parent} {left}--{"o|" if single else "o{"} {name} : "{src}"'
            included.update([parent, name])
        for name, v in cols.items():
            if name not in included and v[0] == domain:
                b += f"\n    {name}"
        b += "\n```\n"

    b += "\n## Nøkler og normalisering\n\n" + cfg["normal_form"].strip() + "\n\n"
    rows = []
    for name, info in cols.items():
        pk = ", ".join(r[0] for r in db.execute(
            "SELECT name FROM pragma_table_info(?) WHERE pk>0 ORDER BY pk", (name,)))
        other = [", ".join(r[2] for r in db.execute("SELECT * FROM pragma_index_info(?)", (idx[1],)))
                 for idx in db.execute("SELECT * FROM pragma_index_list(?)", (name,)) if idx[3] == "u"]
        rows.append((name, pk, "; ".join(sorted(other)) or "–", info[4]))
    b += table(["Tabell", "Primærnøkkel", "Andre fulle unike nøkler", "Radens betydning"], rows)

    def policies(group):
        return table(["Regel", "Krav i D10", "Avgrensning", "Isolert prøve"], [
            (title, ids, desc, ", ".join(cfg["tests"][title].split()))
            for title, ids, desc in cfg[group]])

    c = page("D14c – Integritet og sletting", "storage-rules.yaml")
    c += ("[SQL](../spec/storage.sql) bestemmer referansene. Et sett felt med samme FK-nummer er én "
          "kobling innen barnet. CASCADE er en følge, aldri en tillatelse til å slette forelderen. "
          "Kontroll av administrator, plan, driftsport og gyldig journal kommer i tillegg.\n\n")
    c += table(["Barn", "FK", "Fra", "Forelder", "Til", "Ved sletting"], [
        (name, num, src, parent, dest, mode) for name, num, parent, src, dest, mode in links])
    c += "\n## Vern og ansvar\n\n" + policies("policies")
    c += "\n## Betingede nøkler og utløsere\n\n"
    c += table(["Tabell", "Type", "Regel i SQL"], [
        (n, typ, key) for n, typ, key in db.execute(
            "SELECT tbl_name,type,name FROM sqlite_schema WHERE type IN ('trigger','index') "
            "AND sql IS NOT NULL ORDER BY tbl_name,type,name")])
    d = page("D14d – Transaksjoner og tilbakeføring", "storage-rules.yaml")
    d += cfg["locking"].strip() + "\n\n" + policies("transactions") + "\n"
    d += cfg["recovery"].strip() + "\n"
    controls = read_controls(spec)
    bindings, pages = control_pages(db, cols, controls, req, schema, page, table)
    e = page("D14e – Dataflyt per databasefelt", "storage.sql")
    e += (f"{len(cols)} tabeller · {sum(len(v[-1]) for v in cols.values())} felt. "
          "Planlagt, ikke observert bruk. Skriveansvar og krav i overskriften gjelder tabellen. "
          "Feltleser er en tiltenkt bruk, ikke nødvendigvis eneste leser. Koblingen angir "
          "tilsvarende meldingsfelt (også for import og oppslag), ikke alltid transportretning. "
          "Internt betyr at verdien ikke sendes direkte som meldingsfelt. "
          "Se [koblingskilden](../spec/controls.yaml) og [fraværsreglene](D17a.md). "
          "[D06](D06.md) beskriver meldingene. Alle tidspunkter i ms er Unix-tid, "
          "varighet og differanser er intervaller. Se [D14a](D14a.md) for typer.\n")
    for name, (_, writer, reader, ids, purpose, notes) in cols.items():
        e += f"\n## {name}\n\n{purpose}. **{writer} → {reader}** · {ids}\n\n"
        rows = []
        for key, note in notes.items():
            target, readers = bindings[name + "." + key]
            label = "Internt: " + target[1:] if target.startswith("@") else target
            rows.append((f"`{key}`", note, readers, label))
        e += table(["Felt", "Betydning", "Feltleser", "Kobling eller teknisk bruk"], rows)
    e += "\n## Kontrollerte avledninger\n\n"
    e += table(["Mål", "Grunnlag", "Beregning", "Krav"], controls["derived"])
    e += "\n## Avledede verdier og meldinger\n\n" + cfg["mapping"].strip() + "\n"
    return {"D14b": b, "D14c": c, "D14d": d, "D14e": e, **pages}
