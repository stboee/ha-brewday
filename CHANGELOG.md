# Brew Day Assistant – endringslogg

## Ikke utgitt

## v2027.01.02 – Templatebibliotek, versjonsarkiv og prosedyrebilder

### Før installasjon

Fullfør brygget, velg **Klargjør ny bryggedag** og lagre kladder. Ta en sikkerhetskopi av hele HA-konfigurasjonen med skjult `.storage`. Hvis ZIP-eksport tidligere har feilet, bevar hele templatemappen med alle vedlegg. Velg **Brew Day Assistant 2027.01.02** i HACS eller Marketplace, start Home Assistant på nytt og last nettlesersiden på nytt. [Installasjon og retur](https://github.com/stboee/ha-brewday/blob/v2027.01.02/docs/D11.md)

### Nytt

- **Templatebibliotek** har søk, filtrering, kopiering, navneendring og sletting. **Historikk** viser revisjoner og hvilken template en kopi bygger på.
- **Versjonsarkiv** lar deg gjenopprette som ny kopi, eksportere én eller flere ZIP-filer og rydde manuelt. Ingen versjoner slettes automatisk.
- **Templateeditor** viser faser og timere sammenfoldet ved åpning. Du ser hvilke faser og punkter som har prosedyrer, og kan endre rekkefølgen på vedlegg. Første bilde vises sammen med prosedyren både i editoren og under brygging.
- **Nytt vedlegg** og **Vis vedlegg** ligger øverst i Fasepunkter. Fra **Teknisk** kan du eksportere systeminformasjon for feilsøking. Kontroller filnavn før deling.

### Rettet

- Editor åpner biblioteket uten å velge en template automatisk. **Lagre** oppdaterer eksisterende template. **Lagre som** lager en selvstendig kopi. Endringer er sperret under brygging frem til klargjøring.
- Valgte vedlegg kopieres til templatemappen ved lagring. Ved uregistrerte, endrede eller manglende filer viser **Se avvik** hva som må avklares. Du godkjenner rettingen før mappen endres. Etter retting kan du eksportere en komplett ZIP.

### Data og oppgradering

Versjoner lagres i `.storage/brewday/template-versions/`. Eldre `template-backups/` blir liggende urørt og importeres ikke automatisk. Eksporter ZIP for en separat sikkerhetskopi. Import av eldre JSON 1.0 støttes fortsatt. Ved oppgradering fra utgave 1 må gammel kode og tilhørende arkiv beholdes for tilgang til eldre sesjoner. [Filstruktur og håndtering av avvik](https://github.com/stboee/ha-brewday/blob/v2027.01.02/docs/D18.md)

### Verifikasjon og begrensninger

Utgivelsen krever bestått HACS-kontroll, automatiserte prøver, pakkekontroll, isolert tilbakeføring, Chromium og Home Assistant Container 2026.12.2. Prøvene bruker midlertidige data. Kontroller egne templater og medieformater før første brygg. [Prøvematrise](https://github.com/stboee/ha-brewday/blob/v2027.01.02/docs/provematrise.md)

## v2026.12.31 – Utgave 2 med ny bryggevisning, prosedyrer og filarkiv

### Før installasjon

**Brytende endring. Utgave 2 åpner et nytt arkiv.** Gamle filer blir liggende urørt. Trenger du tilgang til gamle sesjoner i integrasjonen, behold utgave 1 med tilhørende data.

Fullfør brygg og velg **Klargjør ny bryggedag** i gammel versjon. Eksporter templater du vil ta med som JSON. Ta en sikkerhetskopi av hele HA-konfigurasjonen med skjult `.storage` og behold gammel programversjon. Velg **2026.12.31** i HACS eller Marketplace, start Home Assistant på nytt og last nettlesersiden på nytt. [Installasjon og retur](https://github.com/stboee/ha-brewday/blob/v2026.12.31/docs/D11.md)

### Nytt

- **Bryggedag** viser en felles tidslinje med lokale klokkeslett. På brede skjermer får Tidsstyring venstre tredel og Fasepunkter høyre to tredeler. Minuttruter, frister, bekreftelser og kommentarer er beholdt.
- **Templateeditor** viser feltene under valgt fase eller fasepunkt. Legg til trinn, bilder, PDF og video. Eksporter en komplett template som ZIP.
- Åpne prosedyrer under brygging. Lagre egne vedlegg på brygget, fasen eller fasepunktet og kopier ønskede filer til en senere template.
- **Teknisk** har utvidbare kontroller med funn, konsekvens og tiltak. Kontroller og bekreft foreslått gjenoppretting før en endring gjøres.

### Rettet

Etter avbrudd kontrolleres sesjonspekeren og journalen før ny start. Manuelle punkter venter på bekreftelse. Ved flere mulige aktive sesjoner blir start sperret. En ufullstendig siste journallinje kan fjernes etter bekreftelse med originalen bevart.

### Data og oppgradering

Nye data ligger under `.storage/brewday/`. Det gamle `lovelace/`-arkivet migreres ikke. Bruk **Importer** i Templateeditor for hver ønsket JSON 1.0-fil og kontroller beregnede tider før lagring. Hver sesjon får en egen kopi av templaten med vedlegg, en JSONL-journal, egne opplastinger og rapporter. Før endring eller sletting av en lagret template opprettes en komplett ZIP-sikkerhetskopi. [Filstruktur og gjenoppretting](https://github.com/stboee/ha-brewday/blob/v2026.12.31/docs/D18.md)

### Verifikasjon og begrensninger

Prøvd i Home Assistant Container 2026.12.2 med testdata, Chromium på mobil- og PC-bredder, HACS-validering og isolert tilbakeføring. Filgrensene er 128 MiB per vedlegg og 256 MiB per utpakket template. PDF- og videovisning avhenger av nettleseren. Prøv egne filer og sikkerhetskopier før første brygg. Fysisk strømbrudd og full gjenoppretting av et driftsmiljø gjenstår. [Prøveoversikt](https://github.com/stboee/ha-brewday/blob/v2026.12.31/docs/D13.md)

## v2026.12.29 – Samlet templateeditor og nytt lagringssted

### Før installasjon

Oppdater mellom brygg. Ta en gjenopprettbar sikkerhetskopi av HA-konfigurasjonen med hele `.storage` og behold forrige programversjon. Lagre eller eksporter kladder. Velg **2026.12.29** i HACS eller Marketplace, behold eksisterende integrasjon, start Home Assistant på nytt og last nettlesersiden på nytt. [Installasjon og retur](https://github.com/stboee/ha-brewday/blob/v2026.12.29/docs/D11.md)

### Nytt

- **Templateeditor** samler Faser, Fasepunkter og Timere. Bryggedag og Teknisk beholder kortoppsettet. Rediger timere med grafisk valg av hendelser, referanser og tidsforskyvning.
- Åpne, kopier, importer og eksporter JSON 1.0. Bruk **Lagre som** for å prøve en kopi. Flytting viser ny rekkefølge og bevarer faste fase-ID-er og timerkoblinger.
- Aktive fasepunkter bestemmer fasevarigheten. Kontroller listen over endrede tider før overskriving. Første lagring av IPL endrer fire faser og øker summen fra 9 t 20 min til 9 t 45 min.
- Fra denne utgaven gjelder GNU AGPL versjon 3 (`AGPL-3.0-only`). Tidligere MIT-utgaver beholdes. Kildekode og lisens er tilgjengelig fra editoren og i prosjektarkivet.

### Rettet

En registrert kladd sperrer bryggestart. Endringer fra en eldre filversjon avvises. Editor er låst under brygging. Nettleserfanen beholder kladden ved ny innlasting. Lagre før du lukker fanen.

### Data og oppgradering

Lovelace-data flyttes samlet fra `.storage/bryggedagsassistent/lovelace` til `.storage/brewday/lovelace` mellom brygg. Ved åpen journal venter flyttingen til ny dag er klargjort og integrasjonen lastes på nytt. Ved to arkiver stopper oppsettet. Behold begge kopier. Domenet, entitets-ID-ene og P1-databasen beholdes. Ingen omberegning av lagrede templater ved åpning eller av pågående og historiske brygg. Biblioteket sikkerhetskopierer filer før overskriving og sletting.

### Verifikasjon og begrensninger

Kontrollert utprøving med testdata på Home Assistant Container 2026.12.2. [Automatiske prøver](https://github.com/stboee/ha-brewday/actions/workflows/verify.yml) dekker HACS, pakking, migrering i midlertidig HA og nettleser på mobil- og PC-bredde. Egen installasjon og praktisk prøvebrygging gjenstår. JSON 1.0 har 15 faseplasser, 15 punkter per fase og 15 timere. Excel, prosedyrer og medievedlegg inngår ikke i denne utgaven.

## v2026.12.16.1 – Brew Day Assistant med det opprinnelige dashboardet

### Før installasjon

Oppdater mellom brygg. Ta sikkerhetskopi av HA-konfigurasjonen, inkludert `.storage`, og behold den tidligere programutgaven. Bruk prøvebrygg og behold den eksisterende Node-RED-løsningen tilgjengelig.

Velg **2026.12.16.1** i Marketplace eller HACS og start Home Assistant på nytt etter oppdateringen. Har du allerede lagt til integrasjonen, beholder du oppføringen. Bare `bryggedagsassistent.zip` er installasjonspakken. Se [installasjon og retur](https://github.com/stboee/ha-brewday/blob/v2026.12.16.1/docs/D11.md).

### Nytt

- Integrasjonen heter **Brew Day Assistant** og har fått en hvit humlekongle med ravgul hake på grønn bakgrunn. Sidefeltet viser et humlesymbol og «Bryggedag» ved norsk systemspråk eller «Brew Day» ellers.
- De fem fanene **Bryggedag**, **Faser**, **Fasepunkter**, **Timere** og **Teknisk** bruker originalens Lovelace-oppsett. Integrasjonen har egne HA-entiteter og kjører uten Node-RED.
- IPL-malen følger med. Lagre ønskede endringer før start. Bryggingen bruker den lagrede malen. Kommentarer og faseforsøk inngår i HTML-rapporten.

### Rettet

- Det forenklede P1-panelet er erstattet av det opprinnelige kortoppsettet for nye brygg. Start, fasebytte og visning av neste fasepunkt er kontrollert mot referansebrygget.
- Ved oppgradering får oppføringer med det gamle standardnavnet det nye navnet. Egne navn beholdes.

### Data og oppgradering

Domenet `bryggedagsassistent` er uendret. Et åpent P1-brygg beholder P1-panelet til brygget er avsluttet og integrasjonen lastet inn på nytt. Maler, journal og rapporter lagres separat under `/config/.storage/bryggedagsassistent/lovelace/`. Ingen automatisk overføring av historikk fra P1 eller Node-RED.

### Verifikasjon og begrensninger

[GitHub Actions](https://github.com/stboee/ha-brewday/actions/workflows/verify.yml) prøver installasjonspakken i Home Assistant Container 2026.12.2 med Chromium. Prøvene omfatter navn, ikoner, fem faner, 230 entiteter, sammenligning av kort og gjenopptak etter ny innlasting.

Utgaven er til kontrollert utprøving. Oppgradering i eierens installasjon, full HA-omstart, alle feilsituasjoner og fullstendig samsvar i rapportene gjenstår. Administrator styrer bryggingen. Brukere med tilgang til entitetstilstander kan se kommentarer og tidsbegrensede rapportlenker. Assistenten styrer ikke fysisk utstyr.

## v2026.12.16 – Første utgave av Bryggedagsassistent for Home Assistant

### Før installasjon

Dette er en ordinær GitHub-utgave for kontrollert utprøving av P1. Bruk et prøvebrygg og behold eksisterende løsning i drift. Assistenten styrer ikke fysisk utstyr.

Legg til `https://github.com/stboee/ha-brewday` som egendefinert integrasjon i Marketplace. Velg **v2026.12.16**. Forhåndsutgaver trenger ikke aktiveres. Les [installasjon og retur](https://github.com/stboee/ha-brewday/blob/v2026.12.16/docs/D11.md) før oppsett. Bare `bryggedagsassistent.zip` er integrasjonen. Prosjektarkivet inneholder dokumentasjon, kildekode og prøver.

### Nytt

- Åpne Bryggedag i sidefeltet som HA-administrator. Panelet og motoren følger samme integrasjon.
- Importer [IPL-eksemplet i JSON 1.0](https://github.com/stboee/ha-brewday/blob/v2026.12.16/tests/ipl-1.0.json), lagre en revisjon og følg faser, fasepunkter og timere.
- Bekreft neste manuelle punkt, lagre kommentarer, sett bryggingen på pause og fortsett.
- Gjenoppta en aktiv sesjon fra den opprinnelige journalen etter ny innlasting. Se fase, forsøk, punkt og tidsavvik.

### Rettet

- Ved ulagrede endringer velger du om du vil lagre, forkaste eller avbryte før start.
- Dobbelttrykk sperres i to sekunder. Etter forbindelsesbrudd kan panelet hente en lagret kvittering uten å gjenta handlingen.

### Data og oppgradering

Første utgave bruker et eget privat lager med dataversjon 3. Gamle Node-RED-sesjoner og rapporter blir liggende i den gamle løsningen. `build.json` viser kildecommit, avhengigheter og SHA-256 for begge arkivene.

### Verifikasjon og begrensninger

Prøvemålet er Home Assistant Container 2026.12.2. Se [prøvegrunnlaget](https://github.com/stboee/ha-brewday/blob/v2026.12.16/docs/D13.md) og [GitHub Actions](https://github.com/stboee/ha-brewday/actions/workflows/verify.yml). Installasjon via Marketplace, full HA-omstart og oppdatering på eierens vert gjenstår. Excel, full editor, medier og ferdig HTML-rapport kommer senere. Avslutning registrerer en rapportbestilling.
