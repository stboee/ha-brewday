# HA Brewday – overlevering til ny chat

**Sist gjennomgått 15.12.2026.** Prosjekt: [stboee/ha-brewday](https://github.com/stboee/ha-brewday). Arbeidsspråk: norsk. [Dokumentkart](docs/README.md) · [Beslutninger](docs/D01.md) · [Status og kontroller](docs/D13.md)

## Lim dette inn i en ny chat

> Les https://github.com/stboee/ha-brewday/blob/main/OVERLEVERING.md og følg leserekkefølgen der. Kontroller gjeldende main. Oppsummer hvor vi står, hva som er besluttet, hva som fortsatt er forslag, og hva vi bør gjøre først. Forklar omstartseksemplet. Si fra om kilder du ikke fikk lest. Vent med endringer til jeg ber deg starte.

## Hvor står vi?

Ved siste gjennomgang var [AP3.1-1](https://github.com/stboee/ha-brewday/commit/410c7b64dea08e8f20c61a969af4eefb122754ff) siste **designleveranse**, ikke en installasjonskandidat. Kartlegging av gammel løsning, kravrevisjon, arkitektur, SQLite-modell og tillegg for prosedyrer og foto foreligger. Det finnes ikke en ferdig HA-integrasjon, HACS-pakke eller ny Excel-arbeidsbok her. De 102 planlagte produktprøvene er åpne. Beståtte kontroller av skjema og syntetiske data er ikke bevis på fungerende brygging i HA.

Dette er et øyeblikksbilde. Bruk alltid gjeldende kilde før videre arbeid.

## Første lesing

1. Kontroller repository, gren og full commit-ID. Les [README](README.md), [D00 – dokumentkart](docs/README.md) og [D13 – status](docs/D13.md) fra samme revisjon. Se etter nyere endringer. Skill mellom innhold på main, en eventuell publisert tagg med tilhørende pakke og det eieren faktisk har installert. Oppgi «ukjent» når du mangler bevis.
2. Les [D01](docs/D01.md) for eierens valg, også siste avsnitt om åpne forslag. Les [funnene](docs/funn.md) før du viderefører gammel oppførsel. [Bryggeassistent med Node-RED](https://github.com/stboee/bryggeassistent/tree/6897c11cb46aab1ed59eacf024d7e4b4bf00764e) er låst som historisk funksjonsreferanse. Den er ikke byggekilde. Gjæringsassistenten er et annet produkt.
3. Les [D04 – ansvar](docs/D04.md) og [D05 – sesjon](docs/D05.md). Finn krav-ID, kontrakt, test og akseptansekriterium for oppgaven i tabellen under. Følg én handling helt frem til resultatet operatøren ser.
4. Gi en kort kvittering: **Hva har du lest? Hva er besluttet? Hva kan bevises? Hva er åpent? Hva er neste avgrensede oppgave?** Oppgi hvilke kontroller du selv har kjørt og hvilke som bare er dokumentert. Mangler du tilgang, be om riktig revisjon eller de konkrete filene. Ikke fyll hull med antakelser fra en tidligere chat.

## Hvor skal endringer gjøres?

| Oppgave | Rediger kilde ved avtalt endring | Les resultat og sammenheng |
|---|---|---|
| Krav og akseptanse | [Krav, prøve og forventet resultat](spec/requirements.yaml) | [D02 funksjon](docs/D02.md), [D03 teknikk](docs/D03.md), [D10 matrise](docs/D10.md), [prøveplan](docs/akseptanse.md) |
| Historisk sporbarhet | [Klassifisering av kildekrav](spec/crosswalk.yaml) | [Revisjon](docs/revisjon.md) |
| Meldinger mellom moduler | [JSON Schema](spec/contracts.schema.json) | [D06 felt og mottakere](docs/D06.md), [D08 HA](docs/D08.md), [D09 betjening](docs/D09.md) |
| Lager og drift | [SQLite-skjema](spec/storage.sql) og [lagringsregler](spec/storage-rules.yaml) | [D14](docs/D14.md), [D14d transaksjoner](docs/D14d.md), [D14e felt og dataflyt](docs/D14e.md) |
| Template, tid og vedlegg | [D07 formatforslag](docs/D07.md) og [D15 mediebruk](docs/D15.md), med tilhørende kontrakter og krav | Les også D06 og D14. Planlagt format er ikke det samme som en utgitt fil. |

Ikke rediger genererte sider for hånd. Ved konflikt mellom en eierbeslutning, et krav og et skjema: vis konkret avvik og konsekvens. Avklar det som endrer funksjonen før du retter kilden og tilhørende prøve.

## Rammer som må bevares

- Én HA-integrasjon med panel i samme HACS-leveranse. Ingen separat installer eller Node-RED i ny drift. Assistenten styrer ikke fysisk utstyr. Python-motoren beregner hendelser. Applikasjonen lagrer dem før den kvitterer. HA-sensorer og nettleser viser resultatet.
- Én aktiv brygging. Lås publisert templaterevisjon ved start. Ved ulagret kladd: «Lagre og start», «Forkast og start med lagret versjon» eller «Avbryt». Nummerert identitet er ikke utførelsesrekkefølge. Behold import av JSON-template 1.0, ikke migrering av gamle sesjoner.
- Én knapp for neste manuelle punkt, også før tiden, uten ekstra dialog. Skill mellom fysisk dobbelttrykk innen 2 000 ms og ny sending av samme forespørsel. Se K02, K03 og K05. Brygging må fungere på mobil, nettbrett og PC. Editor kan kreve stor skjerm.
- Én privat, normalisert SQLite-database. Ikke gjem strukturer i tekstfelt. Bevar journalen, revisjonene av prosedyrer og private bilder knyttet til riktig kommentar. Arkiver ved slutt. Ny HTML-rapport er en egen utgave, ikke en overskriving.
- Gjenopptak fra journal ved omstart er ikke tilbakeføring av backup. Backup og full tilbakeføring er bare tillatt mellom brygg. Pause er aktiv brygging. Ved tilbakeføring må både kilde og mål være bekreftet inaktive.

## Kontrollspørsmål: Hva skjer ved omstart i Innmesk?

Med 7:43 igjen, en lagret kommentar og 126 sekunders nedetid skal sesjon, faseforsøk, punkt og kommentar være bevart. Vis **5:37 igjen** (463 − 126 = 337 sekunder). Ved pause skal det fortsatt stå **7:43**. Et forfalt manuelt punkt venter på operatøren.

Spor [J03 og J04](docs/D03.md) via [gjenlesing](docs/D05.md), [Hendelse og Visning](docs/D06.md) og `events` / `restorations` i [D14a](docs/D14a.md) til Teknisk og rapport. Det forventes én `state_restored` per aktiv sesjon og oppstarts-ID, med tids- og punktkontekst, aldri et oppdiktet knappetrykk. Ny klienttilkobling er ikke omstart. Sammenlign med [V-J03 og V-J04](docs/D10.md). Dette er forventet atferd, ikke et testresultat.

## Videreføring

1. **Før bygging:** Gå gjennom de åpne valgene i D01. Konkretiser endepunkter, roller, samtidige klienter og utkast, versjonssjekk, transaksjoner og feilforløp. Kontroller HA/HACS-forutsetninger. [Notatet om systemkontroll](docs/notat-systemkontroll.md) er et forslag til hvordan kontraktene kan etterprøves, ikke et vedtak om å endre databasen.
2. **Etter eget klarsignal:** Bygg motor og panel sammen i P1 slik at ett sammenhengende bryggeforløp kan prøves. Fortsett med P2 robusthet, P3 bibliotek og Excel, P4 betjening og P5 rapport. Følg [prøveplanen](docs/akseptanse.md). Første prøve av en funksjon er ikke sluttgodkjenning.
3. **Før produksjon:** Dokumenter installasjon, oppdatering, tilbakeføring og hel bryggedag. Overgang fra gammel løsning krever en egen beslutning.

## Arbeidsform og neste overlevering

- Onboarding alene gir ingen tillatelse til endringer. Ved diskusjon, vent på «start». Hold deg til avtalt omfang. Ikke opprett release, installer, start HA på nytt eller endre driftsdata på grunnlag av dette dokumentet.
- Bruk [kontrollene i D13](docs/D13.md) fra repositoryroten. Kjør først uten `--write`. Etter en avtalt kildeendring: regenerer, se gjennom diff og kjør kontrollene på nytt. Kjør aldri design-SQL mot drift. Målmiljøet er eierens eksisterende HA med separat dataområde. Bruk syntetiske testdata og aldri feilprøver under reell brygging.
- Etter hver arbeidspakke: oppdater beslutninger i D01, faktisk status og testgrunnlag i D13 og sporbarhet i kravkilden. Oppdater dato, øyeblikksbilde og neste steg her. Bevar stabile krav-ID-er og historiske bevis med riktig versjon. Ikke legg private bilder eller bryggelogger i Git.
