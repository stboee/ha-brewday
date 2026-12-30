# Brew Day Assistant – overlevering til ny chat

**Sist gjennomgått 30.12.2026.** Prosjekt: [stboee/ha-brewday](https://github.com/stboee/ha-brewday). Arbeidsspråk: norsk. [Dokumentkart](docs/README.md) · [Beslutninger](docs/D01.md) · [Verifikasjon og kontroller](docs/D13.md)

## Lim dette inn i en ny chat

> Les https://github.com/stboee/ha-brewday/blob/main/OVERLEVERING.md og følg leserekkefølgen der. Kontroller gjeldende main. Oppsummer hvor vi står, hva som er besluttet, hva som fortsatt er forslag, og hva vi bør gjøre først. Forklar omstartseksemplet. Si fra om kilder du ikke fikk lest. Vent med endringer til jeg ber deg starte.

## Hvor står vi?

**30.12.2026 · Utgave 2 er under utforming.** Les [D18](docs/D18.md) etter D01. Eieren har godkjent retningen og arbeidsrekkefølgen. Ny mappestruktur, sesjonspeker og journal, komplette kopier og eksisterende rapportnavn. Ingen migrering. Vurder Systemkontroll, prosedyrer i editoren og dokumentasjon under brygging i prototype før samlet implementasjon. Be om siste tilbakemelding på prototypen dersom den mangler. [Eksempelprøvene](tools/test_edition2.py) er designkontroller. Ingen endring i installasjon, tagg eller publisert pakke i dette steget.

### Siste utgitte versjon

**29.12.2026 · Utgave 1, v2026.12.29.** Eieren godkjente ordinær utgivelse etter beståtte kontroller. Kontroller [utgaven](https://github.com/stboee/ha-brewday/releases/tag/v2026.12.29), `build.json` og [Actions](https://github.com/stboee/ha-brewday/actions/workflows/verify.yml) for samme commit. Installasjon på eierens HA er en separat beslutning. Tidligere utgave fungerte ifølge eieren.

- Samlet [Templateeditor](custom_components/bryggedagsassistent/template-editor.js) erstatter de tre redigeringsfanene. Behold kortoppsettet i Bryggedag og Teknisk. Varighet følger aktive punkter ved lagring. [D01](docs/D01.md) har forrang ved avvik fra eldre krav.
- JSON 1.0 beholdes. Lovelace-arkivet flyttes mellom brygg til `.storage/brewday/lovelace`. Domenet og entitets-ID-ene beholdes. Se [oppgradering og retur](docs/D11.md). Fra denne utgaven gjelder AGPL-3.0-only. Eldre MIT-utgaver beholdes med historikk.
- **Neste kontroll** · Prøv en kopi av IPL på eierens HA etter klarsignal. Kontroller faserekkefølge og timerkoblinger, lagre, velg kopien på Bryggedag og prøv en hel bryggedag.
- **Prioritering per 29.12** · Prosedyrer på både faser og fasepunkter, bilder og illustrasjoner, PDF og video, med relevant visning under brygging. Behold driftssikkerhet, backup og gjenoppretting i planen. Excel er flyttet bak disse brukerfunksjonene. SQLite avventer. Se [D01](docs/D01.md) og det tidligere [designforslaget i D15](docs/D15.md). Se nå [D18](docs/D18.md).

### Status før editorbeslutningen

**16.12.2026 · Ny eierbeslutning.** Flytt [Bryggeassistent 2026.11.07-1](https://github.com/stboee/bryggeassistent/tree/6897c11cb46aab1ed59eacf024d7e4b4bf00764e) til én HA-integrasjon. Bevar utseende og funksjon i alle fem faner. Sammenlign med faktisk leveranse ved avvik i kravtekst. SQLite, medier, nye dialoger, endret profil og nye arbeidsmåter må vente når de påvirker dette målet. Se [D01](docs/D01.md) og [prøvene i D13](docs/D13.md).

- **Utgitt og installert ifølge eieren** · [v2026.12.16](https://github.com/stboee/ha-brewday/releases/tag/v2026.12.16) var P1 med eget panel. Den utgaven avviker vesentlig fra originalen. Eksakt lokalt filavtrykk er ukjent.
- **[v2026.12.16.1](https://github.com/stboee/ha-brewday/releases/tag/v2026.12.16.1) · Brew Day Assistant** · [Original YAML](custom_components/bryggedagsassistent/dashboard.yaml), [HA-kobling](custom_components/bryggedagsassistent/dashboard.py), [230 entiteter](custom_components/bryggedagsassistent/entities.json), [kommandoer](custom_components/bryggedagsassistent/brew.py), [tid](custom_components/bryggedagsassistent/timeline.py), [editor](custom_components/bryggedagsassistent/editor.py), [JSON-journal](custom_components/bryggedagsassistent/archive.py) og [rapport](custom_components/bryggedagsassistent/report.py). Ingen migrering av driftsdata. Kontroller gjeldende commit mot [Actions](https://github.com/stboee/ha-brewday/actions/workflows/verify.yml).
- **Neste forslag** · Kontroller [oppgraderingen](docs/D11.md) og de fem fanene i eierens HA ved neste avtalte prøve. Sammenlign timergrenser, rapportinnhold, avvik og reell omstart med referansen. Installasjon av den nye utgaven er ikke bekreftet. Den opprinnelige P1–P5-planen nedenfor er historikk. Den skal ikke overstyre likhetsmålet. Eieren har bestilt ordinær utgave v2026.12.16.1 med nytt navn og symbol. Installasjon, omstart og overgang til drift avgjøres separat.

### Tidligere plan for P1 og videre arbeid

| Trinn | Planlagt aktivitet | Status og hva som gjenstår |
|---|---|---|
| 1 | Opprette eget HA-prosjekt | Gjort. Arbeidet fortsetter i dette repositoryet. |
| 2 | Kartlegge gammel løsning (AP1) | Gjort for [låst referanse](docs/funn.md). 342 gamle krav er [klassifisert](docs/revisjon.md). |
| 3 | Revidere krav og akseptanse (AP2, deretter løpende) | Forslag foreligger. 106 krav med [planlagte prøver](docs/D10.md); ingen produktprøver godkjent. Gjennomgang gjenstår. |
| 4 | Arkitektur, lager, dataflyt og driftskontroll | AP3–AP4b danner designgrunnlaget. P1a-avgrensning avtalt. Krav og design er fortsatt til gjennomgang. |
| **5** | **P1 – motor og panel sammen** | **[v2026.12.16](https://github.com/stboee/ha-brewday/releases/tag/v2026.12.16) for kontrollert utprøving.** [Isolert kandidat](https://github.com/stboee/ha-brewday/actions/runs/49757716285) besto med Chromium, isolert retur og HA Container 2026.12.2. Kontroller utgavens egen jobb, tagg, notat og filer. P1b på eierens HA krever eget klarsignal. |
| 6 | P2 – robusthet | Ikke startet. Prøv gjentatte faseforsøk, forfall under nedetid, lagringsfeil, backup og full tilbakeføring. |
| 7 | P3 – bibliotek og redigering | Ikke startet. Vis tapsfri rundtur gjennom Excel, import og eksport, med referanser og vedlegg. |
| 8 | P4 – betjening | Ikke startet. Prøv brygging, kamera og Teknisk på mobil, nettbrett og PC; editor på stor skjerm. |
| 9 | P5 – rapport og historikk | Ikke startet. Sammenlign HTML og nedlastede byte med riktig journal, forsøk, tider og vedleggsrevisjoner. |
| 10 | Samlet verifikasjon og stabilisering | Gjenstår. Prøv ren installasjon, Marketplace-oppdatering, tilbakeføring og langvarig bruk. Lukk eller dokumenter avvik. |
| 11 | Kontrollert prøvebrygging | Gjenstår. Følg et helt brygg i målmiljøet med avtalt retrettmulighet. Ingen feilinjeksjon under reell brygging. |
| 12 | Beslutte om HA skal overta | Ikke besluttet. Eieren vurderer bevis og restliste. Ingen automatisk overgang eller utfasing av Node-RED. |

### Fra trinn 4 til trinn 5

- [AP3](docs/D14.md): normalisert SQLite, journal, HTML-arkiv, vedlikehold og tilbakeføring. [AP3.1](docs/D15.md): prosedyrer, revisjonsbundne vedlegg og private bilder.
- **AP4a-1:** [Kildeansvar og arbeidsplan](docs/D16.md), [feltkoblinger](docs/D14e.md), [regler for null](docs/D17a.md), [kontrollkatalog](docs/D17.md) og automatiske designprøver. De fem punktene er behandlet i design og verktøy. De er ikke implementert i HA. [D13](docs/D13.md) viser faktisk testomfang.
- **AP4b-1:** [P1-utvalg og meldinger](docs/D08a.md), [testmiljø og retur](docs/D08.md), [to klienter og feil](docs/D05.md), [startkontroll og kostnad](docs/D16.md). Dette er forslag, ikke produktbevis.
- **P1a:** Eieren godkjente kildekode og testbevis direkte på main, uten release. [Kjøringen](tests/p1a-result.json) gjelder syntetiske sesjoner, ekte Python, SQLite og panelkode, men simulerte HA- og nettlesergrensesnitt. Se [delprøver per krav](docs/D10.md) og [avtalt omfang](docs/D01.md). Ved avslutning bestilles sluttrapporten. HTML-generatoren kommer i P5.
- **Målmiljø:** Eieren oppgir Home Assistant Container 2026.12.2 med Marketplace. [GitHub Actions](.github/workflows/verify.yml) kjører på midlertidig maskin. Se [D13](docs/D13.md) for bevis. Verifisert isolert retrett av motor og lukket SQLite-kopi er ikke retur på eierens HA.
- **Stopp:** Nye utgivelser, installasjon, oppdatering og omstart krever egne beslutninger. Nåværende P1-arkiv er ikke en komplett P2–P5-leveranse. Blant annet Excel, medier og ferdig HTML-rapport gjenstår.

Dette er et øyeblikksbilde, ikke en prosentberegning. Les gjeldende kilder. Oppdater raden for aktivt trinn, neste aktivitet, dato og lenke til bevis ved hver overlevering.

## Første lesing

1. Kontroller repository, gren og full commit-ID. Les [README](README.md), [D00 – dokumentkart](docs/README.md) og [D13 – verifikasjon](docs/D13.md) fra samme revisjon. Se etter nyere endringer. Skill mellom innhold på main, en eventuell publisert tagg med tilhørende pakke og det eieren faktisk har installert. Oppgi «ukjent» når du mangler bevis.
2. Les [D01](docs/D01.md) for eierens valg, også avgrensningen for P1a. Les [funnene](docs/funn.md) før du viderefører gammel oppførsel. [Bryggeassistent med Node-RED](https://github.com/stboee/bryggeassistent/tree/6897c11cb46aab1ed59eacf024d7e4b4bf00764e) er låst som historisk funksjonsreferanse. Den leverte YAML-filen og den synlige oppførselen er fasit. Bruk kun den låste referansen for sammenligning. Gjæringsassistenten er et annet produkt.
3. Les [D04 – ansvar](docs/D04.md) og [D05 – sesjon](docs/D05.md). Finn krav-ID, kontrakt, test og akseptansekriterium for oppgaven i tabellen under. Følg én handling helt frem til resultatet operatøren ser.
4. Gi en kort kvittering: **Hva har du lest? Hva er besluttet? Hva kan bevises? Hva er åpent? Hva er neste avgrensede oppgave?** Oppgi hvilke kontroller du selv har kjørt og hvilke som bare er dokumentert. Mangler du tilgang, be om riktig revisjon eller de konkrete filene. Ikke fyll hull med antakelser fra en tidligere chat.

## Hvor skal endringer gjøres?

| Oppgave | Rediger kilde ved avtalt endring | Les resultat og sammenheng |
|---|---|---|
| Krav og akseptanse | [Krav, prøve og forventet resultat](spec/requirements.yaml) | [D02 funksjon](docs/D02.md), [D03 teknikk](docs/D03.md), [D10 matrise](docs/D10.md), [prøveplan](docs/akseptanse.md) |
| Historisk sporbarhet | [Klassifisering av kildekrav](spec/crosswalk.yaml) | [Revisjon](docs/revisjon.md) |
| Meldinger mellom moduler | [JSON Schema](spec/contracts.schema.json) | [D06 felt og mottakere](docs/D06.md), [D08 HA](docs/D08.md), [D09 betjening](docs/D09.md) |
| P1-utvalg og HA-operasjoner | [P1-grenser](spec/p1.yaml) og meldingsskjemaet | [D08a](docs/D08a.md), [D08](docs/D08.md), [prøveplan](docs/akseptanse.md) |
| Lager og drift | [SQLite-skjema](spec/storage.sql) og [lagringsregler](spec/storage-rules.yaml) | [D14](docs/D14.md), [D14d transaksjoner](docs/D14d.md), [D14e felt og dataflyt](docs/D14e.md) |
| Kontroll og fravær | [Kontroll- og feltkilde](spec/controls.yaml) sammen med D06 og SQLite | [D16 arbeidsplan](docs/D16.md), [D17 kontrollsett](docs/D17.md), [D17a null](docs/D17a.md) |
| Template, tid og vedlegg | [D07 formatforslag](docs/D07.md) og [D15 mediebruk](docs/D15.md), med tilhørende kontrakter og krav | Les også D06 og D14. Planlagt format er ikke det samme som en utgitt fil. |

Ikke rediger genererte sider for hånd. Ved konflikt mellom en eierbeslutning, et krav og et skjema: vis konkret avvik og konsekvens. Avklar det som endrer funksjonen før du retter kilden og tilhørende prøve.

## Rammer for den nye leveransen

Bruk HA-kortene direkte. Ved innlasting erstattes bare entitetsreferansene med ID-ene HA tildelte integrasjonen. En eksisterende Node-RED-installasjon skal forbli uavhengig. Et åpent P1-brygg får P1-panelet til brygget er avsluttet og integrasjonen lastet inn på nytt. Den nye motoren bruker egen JSON-journal. Ved start brukes lagret template også ved ulagrede endringer, slik det er målt i originalen. Bevar samme fane, knapp, informasjon, rekkefølge, respons og handling for hvert steg.

## Tidligere P1-rammer og videre forslag

- Én HA-integrasjon med panel i samme Marketplace-leveranse. Ingen separat installer eller Node-RED i ny drift. Assistenten styrer ikke fysisk utstyr. Python-motoren beregner hendelser. Applikasjonen lagrer dem før den kvitterer. HA-sensorer og nettleser viser resultatet.
- Én aktiv brygging. Lås publisert templaterevisjon ved start. Ved ulagret kladd: «Lagre og start», «Forkast og start med lagret versjon» eller «Avbryt». Nummerert identitet er ikke utførelsesrekkefølge. Behold import av JSON-template 1.0, ikke migrering av gamle sesjoner.
- Én knapp for neste manuelle punkt, også før tiden, uten ekstra dialog. Skill mellom fysisk dobbelttrykk innen 2 000 ms og ny sending av samme forespørsel. Se K02, K03 og K05. Brygging må fungere på mobil, nettbrett og PC. Editor kan kreve stor skjerm.
- Én privat, normalisert SQLite-database. Ikke gjem strukturer i tekstfelt. Bevar journalen, revisjonene av prosedyrer og private bilder knyttet til riktig kommentar. Arkiver ved slutt. Ny HTML-rapport er en egen utgave, ikke en overskriving.
- Gjenopptak fra journal ved omstart er ikke tilbakeføring av backup. Backup og full tilbakeføring er bare tillatt mellom brygg. Pause er aktiv brygging. Ved tilbakeføring må både kilde og mål være bekreftet inaktive.

## Kontrollspørsmål: Hva skjer ved omstart i Innmesk?

Kontroller også [JSON-prøven](tests/test_lovelace.py) med aktiv og pauset sesjon. Med 7:43 igjen til «Fyll meskevann», en lagret kommentar og 126 sekunders nedetid skal sesjon, faseforsøk, punkt og kommentar være bevart. Vis **5:37 igjen** (463 − 126 = 337 sekunder). Ved pause skal det fortsatt stå **7:43**. Et forfalt manuelt punkt venter på operatøren.

Spor [J03 og J04](docs/D03.md) via [gjenlesing](docs/D05.md), [Hendelse og Visning](docs/D06.md) og `events` / `restorations` i [D14a](docs/D14a.md) til Teknisk og rapport. Det forventes én `state_restored` per aktiv sesjon og oppstarts-ID, med tids- og punktkontekst, aldri et oppdiktet knappetrykk. Ny klienttilkobling er ikke omstart. Sammenlign med [V-J03 og V-J04](docs/D10.md). Dette er [gjenskapt i P1a](tests/test_runtime.py) med styrt klokke og gjenåpnet SQLite. I [HA Container](tests/ha_trial.py) er samme sesjon og kommentar også kontrollert etter ny innlasting av integrasjonen. Full HA-omstart med målt avbrudd gjenstår.

## Arbeidsform og neste overlevering

- Onboarding alene gir ingen tillatelse til endringer. Ved diskusjon, vent på «start». Hold deg til avtalt omfang. Ikke opprett release, installer, start HA på nytt eller endre driftsdata på grunnlag av dette dokumentet.
- Bruk [kontrollene i D13](docs/D13.md) fra repositoryroten. Kjør først uten `--write`. Etter en avtalt kildeendring: regenerer, se gjennom diff og kjør kontrollene på nytt. Kjør aldri design-SQL mot drift. Målmiljøet er eierens eksisterende HA med separat dataområde. Bruk syntetiske testdata og aldri feilprøver under reell brygging.
- Etter hver arbeidspakke: oppdater beslutninger i D01, faktisk status og testgrunnlag i D13 og sporbarhet i kravkilden. Oppdater dato, øyeblikksbilde og neste steg her. Regenerer også HTML etter [D13](docs/D13.md). Bevar stabile krav-ID-er og historiske bevis med riktig versjon. Ikke legg private bilder eller bryggelogger i Git.
