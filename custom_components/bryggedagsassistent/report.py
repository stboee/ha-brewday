"""Server-side HTML report using the sections and style of 2026.11.07-1."""
from collections import Counter
from html import escape

from .contracts import NAME, VERSION
from .editor import ENABLED, ordered
from .timeline import MIN, Timeline, duration, pause_between, points

HEADER = """<!doctype html><html lang="no"><head><meta charset="utf-8"><title>Bryggedagsrapport</title><style>
body{font-family:Arial,Helvetica,sans-serif;max-width:1450px;margin:24px auto;padding:0 18px;color:#222;font-size:14px;line-height:1.35}h1,h2{color:#5b3516}table{border-collapse:collapse;width:100%;margin:10px 0 26px;table-layout:fixed}th,td{border:1px solid #c9c9c9;padding:7px 9px;vertical-align:top;overflow-wrap:anywhere}th{background:#bfbfbf;text-align:left}.meta th{width:180px}.note{white-space:pre-wrap;background:#faf8f5;border:1px solid #ddd;padding:10px}.log th:first-child,.buttons th:first-child{width:82px}.log tr.skipped td{background:#fde8e7}.log tr.skipped td:first-child{box-shadow:inset 5px 0 #c0392b}.log tr.comment td{background:#fff8cc}.log tr.comment td:first-child{box-shadow:inset 5px 0 #d6a700}.disabled td{background:#f4f4f4;color:#777}.small{font-size:12px;color:#666}@media print{body{max-width:none;margin:10mm}.log tr.skipped td,.log tr.comment td{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
</style></head><body><h1>Bryggedagsrapport</h1><table class="meta"><tbody>"""
NAMES = dict(started="Start bryggedag", completed="Bryggedag fullført", ended="Bryggedag avsluttet",
             phase_started="Starter fase", phase_closed="Fase avsluttet", previous="Tilbake til forrige fase",
             paused="Pause", resumed="Fortsett", state_restored="State gjenopprettet",
             report="Rapport bestilt", generated="Rapport generert", blocked="Kommando avvist",
             reset="Klargjør ny bryggedag", emergency="Nødavslutning bestilt")


def row(values, css="", header=False):
    tag = "th" if header else "td"
    start = f'<tr class="{css}">' if css else "<tr>"
    return start + "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values) + "</tr>"


def schedule(e, point):
    kind, delta = e["kind"], e.get("delta", 0)
    if kind == "reached":
        return "Fasepunkt nådd ihht tidsplan"
    if kind == "state_restored":
        text = duration(e["elapsed"]) + " inn i fasen"
        if "point" in e:
            text += " · " + duration(abs(delta)) + (" før neste fasepunkt" if delta < 0 else " etter fasepunkt")
        return text
    if kind not in ("deviation", "confirmed", "note"):
        return ""
    name = "Kommentar" if kind == "note" else "Bekreftelsespunkt" if point["requires_confirmation"] else "Fasepunkt"
    if kind == "deviation":
        name += " fasehoppet"
    return name + (" på tidsplan" if not delta else
                   " " + duration(abs(delta)) + (" før tidsplan" if delta < 0 else " etter tidsplan"))


def render(session, now, local):
    plan, events = session["plan"], session["events"]
    view = Timeline(plan, events, now)
    html = [HEADER]
    for key, value in (("Template", session["file"]), ("Status", view.status),
                       ("Start", local(view.start)), ("Slutt", local(view.end) if view.end else "-"),
                       ("Generert", local(now)), ("Generert av", f"{NAME} {VERSION}")):
        html.append(f"<tr><th>{key}</th><td>{escape(value)}</td></tr>")
    html.append('</tbody></table><h2>Template-notat</h2><div class="note">' + escape(plan["note"] or "–") + "</div>")

    def table(name, columns, rows, css="", empty=""):
        tag = f'<table class="{css}">' if css else "<table>"
        html.extend([f"<h2>{name}</h2>", tag, "<thead>", row(columns, header=True), "</thead><tbody>"])
        html.extend(rows or [f'<tr><td colspan="{len(columns)}">{empty}</td></tr>'])
        html.append("</tbody></table>")

    def clock(ts):
        return local(ts, "%H:%M:%S") if ts is not None else ""

    table("Plan", ["ID", "Rekkefølge", "Status", "Fase", "Plan min", "Lagrede punkter", "Aktive punkter"],
          [row([p["id"], p["order_id"], ENABLED[p["enabled"]], p["title"] or "Uten navn", p["duration_min"],
                len(p["items"]), len(points(p))], "" if p["enabled"] else "disabled") for p in ordered(plan["phases"])],
          "plan")
    counts = Counter(a["phase"]["id"] for a in view.attempts)
    seen, phase_rows = Counter(), []

    def label(key, n):
        if not key:
            return ""
        return view.by_id[key]["title"] + (f" (forsøk {n})" if counts[key] > 1 else "")

    for a in view.attempts:
        phase, start, end = a["phase"], a["start"], a["end"]
        key, total = phase["id"], phase["duration_min"]
        seen[key] += 1
        actual = paused = diff = ""
        if end:
            pause = pause_between(view.pauses, start, end)
            actual, paused = (max(0, end - start - pause) + MIN // 2) // MIN, (pause + MIN // 2) // MIN
            diff = actual - total
        phase_rows.append(row([(clock(start) + " – " + clock(end)).rstrip(), label(key, seen[key]), total,
                               actual, paused, diff]))
    phase_rows.extend(row(["", p["title"], p["duration_min"], "", "", ""])
                      for p in view.phases if not counts[p["id"]])
    table("Faser: planlagt vs. reell tidsbruk", ["Start/slutt", "Fase", "Plan min", "Reell min", "Pause min", "Avvik"],
          phase_rows)
    items = {i["id"]: i for p in view.phases for i in p["items"]}
    log, buttons = [], []
    for e in events:
        kind, key = e["kind"], e.get("phase")
        title = label(key, e.get("attempt", 0))
        if kind == "upload":
            log.append(row([clock(e["at"]), title, e.get("point", "Vedlegg"), e["file"], e["caption"], ""]))
            continue
        if kind == "button":
            buttons.append(row([clock(e["at"]), title, e.get("name", "–"), e["label"], e["command"], e["result"]]))
            continue
        point = items.get(e.get("point"), {})
        name = NAMES.get(kind) or point.get("name", "")
        description = e.get("description", point.get("description", ""))
        if kind == "state_restored":
            description = "Gjenopprettet fra sesjonsjournal ved systemoppstart"
            if point:
                description += " ved fasepunkt " + point["name"]
        elif kind in ("phase_started", "phase_closed"):
            description = view.by_id[key]["title"]
        elif kind == "paused":
            description = "Bryggedagen satt på pause"
        elif kind == "resumed":
            description = "Bryggedagen fortsetter"
        text = e.get("text", point.get("expected_value", ""))
        css = "skipped" if kind == "deviation" else "comment" if kind == "note" else ""
        log.append(row([clock(e["at"]), title, name, description, text, schedule(e, point)], css))
    table("Kronologisk logg", ["Klokkeslett", "Fase", "Fasepunkt navn", "Fasepunktbeskrivelse",
                               "Forventet verdi/kommentar", "Tidsplan"], log, "log", "Ingen logghendelser ennå")
    codes = {"Aktiv": "active", "Venter på start": "waiting", "Venter på slutt": "waiting_end",
             "Over tiden": "overdue", "Fullført": "completed"}
    table("Tidsmålinger", ["Timer", "Start", "Slutt", "Resultat", "Status"],
          [row([t["name"], clock(t["start"]), clock(t["end"]), t["display_text"], codes[t["status"]]])
           for t in view.timers()], empty="Ingen aktiverte timere")
    table("Knappetrykk fra dashboard", ["Klokkeslett", "Fase", "Fasepunkt navn", "Knapp", "Kommando", "Resultat"],
          buttons, "buttons", "Ingen knappetrykk registrert")
    html.append('<p class="small">Rapporten er generert fra bryggedagens autoritative sessionjournal.</p></body></html>')
    return "".join(html).encode("utf-8")
