# Brew Day Assistant – endringslogg

## Ikke utgitt

**2026.12.31a1 · Utgave 2 under utvikling. Bryter med tidligere lagring.**

- Avslutt brygg i gammel versjon. Sikre kode og data samlet. Ingen migrering eller lesing av gammelt arkiv. Tidligere data blir liggende. Se [installasjon og retur](docs/D11.md).
- Bryggedag får tidslinje med klokkeslett, samlet tidsstyring og bredere plass til fasepunkter. Beholder minuttruter, frister og kommentarer.
- Rediger ordinære felt, trinn og vedlegg under valgt rad. Flytt en hel template som ZIP. Åpne kopierte prosedyrer og lagre egne vedlegg under brygging.
- Nytt [filarkiv](docs/D18.md) med liten peker, journal per sesjon, komplette sikkerhetskopier og rapporter under sesjonen. Systemkontroll tilbyr forklaring og bekreftet gjenoppretting ved entydig grunnlag.
- [Brukerkrav](docs/D02.md), kildearkiv, kravlogg og [prøver](docs/D13.md) følger utviklingen. Eldre P1-panel er tatt ut. Se prøvematrise før bruk.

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
