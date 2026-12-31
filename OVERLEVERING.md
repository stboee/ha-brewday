# Brew Day Assistant · overlevering

31.12.2026 · [Repository](https://github.com/stboee/ha-brewday) · Arbeidsspråk norsk

## Leserekkefølge

1. Kontroller gren, commit, [siste ordinære utgave](https://github.com/stboee/ha-brewday/releases/latest) og [README](README.md). Skill mellom publisert pakke, utviklingskode, prototype og installasjonen eieren faktisk bruker.
2. Les [brukerkrav og akseptanse](docs/D02.md) før [beslutninger](docs/D01.md). Se [prøvematrise med åpne kontroller](docs/provematrise.md). Bruk [kilderegisteret](docs/revisjon.md) og [observasjoner](docs/funn.md) når en detalj er usikker. Åpne aktuell YAML, skjermbilde og funksjon før du endrer betjeningen.
3. Les [filstruktur og omstart](docs/D18.md), [prøver](docs/D13.md) og [installasjon og retur](docs/D11.md). [Dokumentkart](docs/README.md).
4. Oppgi hva som er besluttet, foreslått, målt og uavklart. Oppgi kilder du ikke har kunnet kontrollere. Vent på oppdrag før installasjon eller publisering.

## Status og neste prioritet

[v2026.12.31](https://github.com/stboee/ha-brewday/releases/tag/v2026.12.31) er utgave 2. Eieren har godkjent ordinær utgivelse. Kontroller tagg, siste utgave og [Actions](https://github.com/stboee/ha-brewday/actions/workflows/verify.yml) før videre arbeid. Installasjon i eierens HA er en egen oppgave.

**Oppgrader bare mellom brygg.** Ingen migrering av gammelt arkiv. Behold [v2026.12.29](https://github.com/stboee/ha-brewday/releases/tag/v2026.12.29) med tilhørende data for å åpne utgave 1-sesjoner. Eldre JSON-templater kan importeres enkeltvis. Se [installasjon og retur](docs/D11.md).

Utgangspunktet er godkjent prototype 6. [Bryggedag og Teknisk](custom_components/bryggedagsassistent/workspace.js), [editor](custom_components/bryggedagsassistent/template-editor.js) og [filarkiv](docs/D18.md) er koblet sammen. Fra 951 px ligger Tidsstyring til venstre og Fasepunkter til høyre i forholdet 1 til 2. Behold de tomme plassene. `tests/reference.yaml` er den frosne referansen fra utgave 1. Nye kort prøves med nettleser. [Kildene](docs/kilder/README.md) og endringsloggen for krav skal følge videre arbeid.

Prioriter praktisk kontroll av [åpne punkter](docs/provematrise.md) med kopi av egen template i isolert HA. Test lang bryggedag, tapt forbindelse, PDF/video på målutstyr og gjenoppretting fra sikkerhetskopi. Excel venter. Ikke flytt eller slå sammen gamle og nye lagre.

**Omstartsprøven** har 7:43 igjen til Fyll meskevann, samme faseforsøk og en lagret kommentar. 126 sekunder nedetid gir 463 − 126 = 337 sekunder, altså 5:37 igjen. Ved pause er det 7:43. Manuelle punkter som forfaller under nedetid skal fortsatt vente på operatøren.

[Historisk overlevering med tidligere planer og kilder](https://github.com/stboee/ha-brewday/blob/f88768346b3ec4f7c686504d4a7ea47d39836830/OVERLEVERING.md)
