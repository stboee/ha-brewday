# HA Brewday · dokumentkart

**Arbeidspakke 4a · AP4a-1 · 15.12.2026 · til gjennomgang.** Ingen installasjonskandidat. Ingen endring av den gamle løsningen.

**Ny samtale:** [Overlevering og leserekkefølge](../OVERLEVERING.md) · [Sammenligning med Gjæringsassistentens systemkontroll](notat-systemkontroll.md) (vurdering, ikke krav).

**[Plan og status i 12 trinn](../OVERLEVERING.md)** · [Arbeidsplan](D16.md) · [Kontrollkatalog](D17.md) · [Når er null riktig?](D17a.md) · [Samlet leseutgave](plan-og-kontroller.html) (last ned og åpne i nettleser).

Begynn med [de konkrete valgene i D01](D01.md), deretter [betjening](D09.md), [sesjonsforløp](D05.md) og [lagring og vedlikehold](D14.md). For eksempel: søk etter **J03** i [D10](D10.md) for å se nøyaktig hvordan en omstart med 7:43 igjen skal prøves.

| ID | Dokument / ansvar | Status og grunnlag |
|---|---|---|
| D00 | Dette kartet · felles | Styrer leserekkefølge og kildeansvar |
| D01 | [Mål og beslutninger](D01.md) · produkteier | Valg A1–A4, avgrensning og gjenstående gjennomgang |
| D02 | [Funksjonelle krav](D02.md) · operatør og motor | Avledet forslag fra [krav og prøver](../spec/requirements.yaml) |
| D03 | [Tekniske krav](D03.md) · lager, HA og leveranse | Samme kilde som D02 |
| D04 | [Systemarkitektur](D04.md) · hele integrasjonen | Valgt lager, foreslått ansvarsdeling og risiko |
| D05 | [Detaljdesign](D05.md) · sesjon og lager | Avgrenset til kritisk forløp; les sammen med D06 |
| D06 | [Datamodell og modulkontrakter](D06.md) · alle moduler | Avledet fra [JSON Schema](../spec/contracts.schema.json) |
| D07 | [Template, Excel og tid](D07.md) · bibliotek og motor | Formatforslag, bruker D06 |
| D08 | [HA-grensesnitt](D08.md) · adapter og publisering | Mål for prototype, bruker D04 og D06 |
| D09 | [Skjermbilder og rapportmodell](D09.md) · panel og rapport | Planlagt betjening, ikke ferdig grensesnitt |
| D10 | [Krav → prøve → akseptanse](D10.md) · verifikasjon | Avledet. [Prøveplan og beviskrav](akseptanse.md) |
| D11 | Installasjon og vedlikehold · HA | Utsettes til prøvd installasjon; rammer i D08 |
| D12 | Brukerveiledning · operatør | Utsettes til brukerflyt kan demonstreres |
| D13 | [Status og overlevering](D13.md) · prosjekt | Faktisk leveranse og neste beslutningspunkt |
| D14 | [Lagring, vedlikehold og gjenoppretting](D14.md) · lager og drift | Detaljdesign med regler for import, backup, reparasjon og sletting |
| D14a | [Tabeller og nøkler](D14a.md) · lager | Genereres fra [SQLite-skjemaet](../spec/storage.sql) |
| D14b | [Relasjonsdiagram og normalisering](D14b.md) · lager | Primærnøkler, kardinalitet og vurdering av avhengigheter |
| D14c | [Relasjoner og slettingsregler](D14c.md) · lager | Koblinger i SQL, livsløp og tilhørende kontroller |
| D14d | [Transaksjoner og tilbakeføring](D14d.md) · drift | [Regler](../spec/storage-rules.yaml), rekkefølge, avbrudd og retur |
| D14e | [Felt og dataflyt](D14e.md) · alle moduler | Feltkoblinger, intern bruk og avledninger fra SQL og kontrollkilden |
| D15 | [Prosedyrer, media og bilder fra bryggedagen](D15.md) · bibliotek og sesjon | Bruk, tilgang, eierskap, Excel, ZIP og opprydding |
| D16 | [Gjennomføringsplan og kildeansvar](D16.md) · felles | Fem leveranser i AP4a og sjekkliste for AP4b |
| D17 | [Systemkontroll](D17.md) · drift | Generert kontrollregister, roller, påkrevde mottakere og skjemareferanse fra [kontrollkilden](../spec/controls.yaml) og SQL |
| D17a | [Når er null riktig?](D17a.md) · alle moduler | Genereres fra samme kilde og kontrolleres mot D06 og D14a |

**Sporbarhet:** [342 opprinnelige krav med vurdering](revisjon.md) fra [kilderegister](../spec/crosswalk.yaml). [Kontroll mot faktisk løsning](funn.md). Kilder fra gammelt prosjekt er historisk grunnlag, ikke bindende for integrasjonen. Eksterne lenker til kilder krever nett. Lokale tabeller kan leses uten nett.

**Ved uenighet:** Godkjente produktvalg går foran forslag. Etter godkjenning styrer kravkilden forventet atferd og skjemaet feltformatet. Stopp ved konflikt og rett kilden med en prøve før regenerering. Forklarende tekst er ikke et ekstra register.
