"""Render an offline review of the plan and control tables. No remote scripts or assets."""
import argparse
from html import escape
from pathlib import Path
import re
import subprocess

from design import ROOT, DOC, check_links, read_sources, render, validate

TARGET = DOC / "plan-og-kontroller.html"
PARTS = {"OVERLEVERING.md": "Plan og status", "docs/D16.md": "Arbeidsplan",
         "docs/D01.md": "Valg", "docs/D05.md": "Sesjon", "docs/D08.md": "HA og Marketplace",
         "docs/D08a.md": "P1-grenser", "docs/akseptanse.md": "Prøver", "docs/D13.md": "Bevis",
         "docs/D17.md": "Systemkontroll", "docs/D17a.md": "Nullverdier", "docs/D14e.md": "Feltflyt",
         "docs/D11.md": "Installasjon", "docs/D18.md": "Utgave 2"}
STYLE = """
:root{color-scheme:light dark;--page:#f7f6f1;--ink:#192f36;--paper:white;--accent:#08675c;--rule:#cedad6}
@media(prefers-color-scheme:dark){:root{--page:#112428;--ink:#e9f2ef;--paper:#182f35;--accent:#86dfc6;--rule:#486169}}
*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);font:16px/1.56 system-ui,sans-serif}
nav{position:sticky;top:0;background:#103b41;padding:.85rem 4%;display:flex;gap:1.25rem;overflow:auto}
nav a{white-space:nowrap;color:white;text-decoration:none;font-weight:600}nav a:hover{text-decoration:underline}
main{max-width:1380px;margin:auto;padding:1em 4%}section{scroll-margin-top:4.5em}
h1,h2,h3{line-height:1.2;overflow-wrap:anywhere}h1{margin-top:1.6em;font-size:clamp(1.7rem,3vw,2.6rem)}
h2{margin:1.7em 0 .5em;color:var(--accent)}p,li,blockquote{max-width:85ch;overflow-wrap:anywhere}
blockquote{margin-left:0;border-left:4px solid var(--accent);padding:.7em 1.2em;background:var(--paper)}
a{color:var(--accent)}li+li{margin-top:.48em}code{font-size:.94em}
.grid{overflow:auto;margin:1em 0}table{width:100%;border-collapse:collapse;font-size:.93em;background:var(--paper)}
th,td{text-align:left;vertical-align:top;padding:.64em .72em;border-bottom:1px solid var(--rule)}
td{min-width:6em;overflow-wrap:anywhere}th{background:#225759;color:white}tr:nth-child(even){background:var(--page)}
tr:hover{outline:2px solid var(--accent);outline-offset:-2px}td:first-child{font-weight:600}
#part0 table tr td:nth-child(2){min-width:13em}#part2 table:first-of-type td{min-width:5em}
@media print{nav{display:none}.grid{overflow:visible}section{break-before:page}table{font-size:8pt}
tr{break-inside:avoid}h1,h2{break-after:avoid}th{color:black;background:#ddd}}
"""


def generate(sources):
    numbers = {name: f"part{i}" for i, name in enumerate(PARTS)}
    out = ['<!doctype html><html lang="nb"><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width,initial-scale=1">',
           '<title>HA Brewday – plan og kontroller</title><style>' + STYLE + '</style><body><nav>']
    for name, title in PARTS.items():
        out.append(f'<a href="#{numbers[name]}">{escape(title)}</a>')
    out.append('</nav><main><p>HA BREWDAY · ' + escape(sources[0]["versjon"]) +
               ' · P1 · prøvekandidat. Andre dokumenter åpnes på GitHub (main).</p>')
    for path, ident in numbers.items():
        def href(match):
            target = match[1]
            if target.startswith(("https://", "#")):
                return match[0]
            file = ((ROOT / path).parent / target).resolve().relative_to(ROOT).as_posix()
            url = "#" + numbers[file] if file in numbers else "https://github.com/stboee/ha-brewday/blob/main/" + file
            return 'href="' + escape(url, quote=True) + '"'

        html = subprocess.run(["pandoc", "--from=gfm", "--to=html5", "--wrap=none", "--id-prefix=" + ident + "-",
                               str(ROOT / path)], check=True, stdout=subprocess.PIPE, encoding="utf8").stdout
        body = re.sub(r'href="([^"]+)"', href, html)
        body = body.replace("<table>", '<div class="grid"><table>').replace("</table>", "</table></div>")
        out.append(f'<section id="{ident}">{body}</section>')
    out.append("</main></body></html>\n")
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    sources = read_sources()
    validate(*sources)
    for path, body in render(*sources).items():
        if path.read_bytes() != body.encode():
            raise SystemExit("Regenerer først: " + str(path))
    output = generate(sources).encode()
    if args.write:
        TARGET.write_bytes(output)
    if not TARGET.is_file() or TARGET.read_bytes() != output:
        raise SystemExit("Utdatert: " + str(TARGET))
    check_links()
    print("HTML OK:", TARGET.name, len(PARTS), "kapitler")


if __name__ == "__main__":
    main()
