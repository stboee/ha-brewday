# Brew Day Assistant – endringslogg

## Ikke utgitt

**2026.12.29a1 · Utviklingsversjon**

- Templateeditor erstatter Faser, Fasepunkter og Timere. Bryggedag og Teknisk beholder oppsettet. Bruk biblioteket for å åpne, kopiere, importere, eksportere og lagre JSON 1.0.
- Aktive fasepunkter bestemmer varigheten ved lagring. Kontroller endrede tider før overskriving. Første lagring av IPL endrer fire faser og gir 9 t 45 min. Eksisterende filer og åpne sesjoner blir ikke omberegnet ved innlasting i bryggemotoren.
- Lagring kontrollerer filversjon og tar sikkerhetskopi. Editor er låst under brygging. Lagre kladder før du lukker nettleserfanen.
- Ta sikkerhetskopi av skjult lagring før oppgradering. Lovelace-mappen flyttes mellom brygg til `.storage/brewday/lovelace`. Se [oppgradering og retur](docs/D11.md). P1-databasen og integrasjonsdomenet er uendret.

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
- Gjenoppta en aktiv sesjon fra SQLite-journalen etter ny innlasting. Se fase, forsøk, punkt og tidsavvik.

### Rettet

- Ved ulagrede endringer velger du om du vil lagre, forkaste eller avbryte før start.
- Dobbelttrykk sperres i to sekunder. Etter forbindelsesbrudd kan panelet hente en lagret kvittering uten å gjenta handlingen.

### Data og oppgradering

Første utgave bruker en privat SQLite-database med dataversjon 3. Gamle Node-RED-sesjoner og rapporter blir liggende i den gamle løsningen. `build.json` viser kildecommit, avhengigheter og SHA-256 for begge arkivene.

### Verifikasjon og begrensninger

Prøvemålet er Home Assistant Container 2026.12.2. Se [prøvegrunnlaget](https://github.com/stboee/ha-brewday/blob/v2026.12.16/docs/D13.md) og [GitHub Actions](https://github.com/stboee/ha-brewday/actions/workflows/verify.yml). Installasjon via Marketplace, full HA-omstart og oppdatering på eierens vert gjenstår. Excel, full editor, medier og ferdig HTML-rapport kommer senere. Avslutning registrerer en rapportbestilling.
