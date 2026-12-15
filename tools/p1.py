"""Design checks and a readable view of the first end-to-end trial. No HA runtime."""
from collections import Counter
from jsonschema import Draft202012Validator


def check(ok, label):
    if not ok:
        raise ValueError("P1: " + label)


def verify(cfg, req, schema):
    check(cfg["version"] == req["versjon"], "versjon")
    check((cfg["domain"], cfg["api"], cfg["role"]) == ("bryggedagsassistent", 1, "admin"), "tilgang")
    check(cfg["max_json_bytes"] == 5 * 1024**2, "importgrense")
    target = cfg["target"]
    check(set(target) == {"core", "installation", "distribution"} and target["core"]
          and target["installation"] == "Container" and target["distribution"] == "marketplace", "målmiljø")
    models = schema["$defs"]
    actions = set(cfg["actions"])
    check(actions == {"pause", "resume", "confirm", "next", "note", "end"}, "handlinger")
    check(actions <= set(models["Kommando"]["properties"]["action"]["enum"]), "kommando")
    check(actions <= set(models["Visning"]["properties"]["allowed"]["items"]["enum"]), "visning")
    ids = {r["id"] for r in req["krav"] if r["trinn"] == 1}
    covered = Counter()
    for name, keys, first, later in cfg["slices"]:
        check(all(s.strip() for s in (name, keys, first, later)), "ufullstendig prøve")
        covered.update(keys.split())
    check(covered == Counter(ids), "manglende, dobbelt eller feilplassert krav")
    writes = {"publish": "Bibliotek", "start": "Start", "command": "Kommando"}
    reset = {"hello", "subscribe", "draft"}
    reads = {"plans", "plan", "import", "inspect", "receipt", "archive", "history", "close_status"}
    check(Counter(r[0] for r in cfg["routes"]) == Counter(set(writes) | reset | reads), "operasjonssett")
    for op, request, response, mode, keys, note in cfg["routes"]:
        check(mode == ("write" if op in writes else "reset" if op in reset else "read"), op)
        check(keys and set(keys.split()) <= ids and note.strip(), op)
        if op in writes:
            check(request == writes[op] and response == ("Startresultat" if op == "start" else "Svar"), op)
        if op == "import":
            check((request, response) == ("JSON-1.0", "Importutkast"), op)
        elif op in {"plans", "subscribe", "inspect", "archive"}:
            check(request == "-", op)
        else:
            check(request in models and models[request]["x-producer"] == "Panel", op)
        result = response.removesuffix("[]")
        check(result in models, op)
        if op == "draft":
            check(request == response == "Kladd", op)
        else:
            check("Panel" in models[result]["x-consumers"], op)
    return ids


def example_allowed(cfg, schema, op, data, *, admin, client, server):
    """Oracle for a decoded request, before stateful checks in D05."""
    if not admin:
        return False
    route = next((r for r in cfg["routes"] if r[0] == op), None)
    if not route:
        return False
    if op != "hello" and (client != {"api": cfg["api"], "panel_version": server} or
                          not example_allowed(cfg, schema, "hello", client, admin=admin,
                                              client=None, server=server)):
        return False
    key = route[1]
    if key == "JSON-1.0":
        raise ValueError("Egen filadapter, se D07")
    if key == "-":
        return data is None
    if not Draft202012Validator({"$defs": schema["$defs"], "$ref": "#/$defs/" + key}).is_valid(data):
        return False
    if op == "command":
        return data["action"] in cfg["actions"] and not data["photos"]
    if op == "publish":
        plan = data["candidate"]
        return data["operation"] in {"save", "import"} and not plan["attachments"] and not any(
            phase["attachments"] for phase in plan["phases"]) and not any(
            point["attachments"] for phase in plan["phases"] for point in phase["items"])
    return True


def p1_page(cfg, req, schema, page, table):
    ids = verify(cfg, req, schema)
    source = {r["id"]: r["test"]["id"] for r in req["krav"]}
    body = page("D08a – Første prøvebrygg: omfang og meldinger", "p1.yaml")
    body += ("[D08 tilgang og retur](D08.md) · [D06 felter](D06.md) · [D05 tilstand](D05.md) · "
             "[Prøveforløp](akseptanse.md) · [D10 akseptanse](D10.md)\n\n"
             f"**{len(ids)} av {len(source)} krav** er planlagt for P1. Se [kjørte delprøver](D13.md). Ingen er godkjent. "
             "Hver V-ID har samme krav-ID etter bindestreken. En prøve av en del er ikke sluttakseptanse.\n\n")
    body += table(["Område", "Hovedprøver fra D10", "Første del", "Gjenstår"], [
        (name, " ".join(source[k] for k in keys.split()), first, later)
        for name, keys, first, later in cfg["slices"]])
    domain, api = cfg["domain"], cfg["api"]
    body += (f"\n## {len(cfg['routes'])} operasjoner · API {api}\n\n"
             f"Prøvemål: HA {cfg['target']['installation']} {cfg['target']['core']} med innebygd Marketplace. "
             f"Panel → HA-adapter → modul, svar tilbake til panelet. Alle krever HA-{cfg['role']}. "
             "Feil: Feil eller det avtalte svarets feilfelt, se D08. - betyr uten nyttelast, [] betyr liste. "
             "Kladd returneres uendret som ekko. Hver tilkobling starter med hello.\n\n")
    body += table(["Type eller HTTP-sti", "Inn", "Ut", "Ved brudd", "Krav", "Vilkår"], [
        ((f"POST /api/{domain}/v{api}/import" if op == "import" else f"{domain}/v{api}/{op}"),
         request, response, mode, keys, note) for op, request, response, mode, keys, note in cfg["routes"]])
    return body + (f"\nP1-handlinger: {', '.join(cfg['actions'])}. Maksimum ved import: {cfg['max_json_bytes']} byte. "
                   "read: les på nytt. reset: forkast tilkoblingsstatus og registrer på nytt. "
                   "write: behold forespørsels-ID og avstem med receipt og ny lesing. Ikke gjenta automatisk. "
                   "Ved avbrutt import må brukeren velge fil på nytt.\n")
