# HA Brewday – endringslogg

## Ikke utgitt

### Før installasjon

P1 er en prøvekandidat, ikke en utgivelse. Ingen tagg eller installasjon hos eieren. Ikke installer fra main. Se [D11](docs/D11.md).

### Nytt

- Pakke for Marketplace, ferdige oversettelser, integrasjonsikon og separat prosjektarkiv.
- GitHub Actions med isolert Chromium, HA Container og prøve av retur til forrige motor og inaktiv database.
- Samlet panel, Python-motor og SQLite-journal. Import av JSON 1.0, lagrede revisjoner og valg ved ulagret endring.
- Tidlig bekreftelse, dobbelttrykkvern, notater, timere, pause og én sluttbestilling per avsluttet brygg.
- Gjenoppretting viser fase, forsøk, punkt og tid. Den legger ikke inn et knappetrykk.
- Målmiljø for videre prøving: Home Assistant Container 2026.12.2 med innebygd Marketplace.

### Rettet

- Ny forbindelse sjekker versjon før nytt abonnement. Tapt svar avstemmes mot opprinnelig kvittering.
- Kontroll av utgivelsesdato, dagsrevisjon, versjonssamsvar og endringslogg før publisering.

### Data og oppgradering

SQLite dataversjon 3 er uendret. Ingen migrering av Node-RED-sesjoner. Ingen oppgradering fra tidligere utgitt integrasjon.

### Verifikasjon og begrensninger

Se [prøver og avgrensninger](docs/D13.md). Testene bruker syntetiske sesjoner. GitHub-resultater gjelder bare testet commit. Installasjon via Marketplace hos eieren er ikke verifisert. Ventende sluttrapport er ikke en ferdig HTML-fil.
