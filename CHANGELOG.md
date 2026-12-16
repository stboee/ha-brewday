# HA Brewday – endringslogg

## Ikke utgitt

- Tilbake til originaldashboardet fra Bryggeassistent 2026.11.07-1 med fem faner. Egne HA-entiteter og JSON-filer holder utprøvingen adskilt fra Node-RED og P1.
- Testversjon. Ingen automatisk konvertering av eldre sesjoner. Et åpent P1-brygg beholder P1-panelet til det er avsluttet og integrasjonen lastet inn på nytt.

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
