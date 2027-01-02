# Hvilke deler av kravene prøves?

Generert fra [prøvekoblingene](../spec/akseptanse.yaml). Les [kravteksten](D02.md) først. Dette er en plan. Faktiske resultater for hver revisjon står i [GitHub Actions](https://github.com/stboee/ha-brewday/actions/workflows/verify.yml).

**Produkt** betyr en avgrenset prøve av levert kode eller kort. **Modell** gjelder kun et skjema eller en forsøksmodell. **Åpen** betyr at ingen delprøve er koblet til. Siste kolonne må følges opp også etter grønt bygg.

| ID | Operatøroppgave | Prøver | Gjenstår å kontrollere |
|---|---|---|---|
| B01 | Språk, faner og kortrekkefølge | Produkt · [test_views](../tests/test_edition_archive.py) · Modell · [test_original_dashboard](../tests/test_lovelace.py) · Modell · [test_layout](../tools/test_dashboard.py) | Kontroller plass og lesbarhet på mobil, nettbrett og stor skjerm med lange verdier. |
| B02 | Valg av template og sperre ved start | Produkt · [test_saved_and_external_changes](../tests/test_lovelace.py) · Produkt · [test_maintenance](../tests/test_edition_archive.py) · Modell · [test_layout](../tools/test_dashboard.py) | Prøv feilretting fra startkortet med ulagret kladd og ugyldig fil. |
| B03 | Templatebibliotek og samtidig redigering | Produkt · [test_template_conflict_and_delete](../tests/test_template_library.py) · Produkt · [test_template_limits](../tests/test_template_library.py) · Produkt · [test_zip](../tests/test_edition_archive.py) · Produkt · [test_maintenance](../tests/test_edition_archive.py) | Kontroller import, eksport, angre, gjør om, feilplassering og lagring fra to nettlesere. |
| B04 | Faser, fasepunkter og stabile koblinger | Produkt · [test_all_slots_and_template_save](../tests/test_lovelace.py) | Følg en timerkobling etter flytting, deaktivering og ny åpning i samlet editor. |
| B05 | Automatisk fasevarighet | Produkt · [test_automatic_ipl_durations](../tests/test_template_library.py) · Produkt · [test_template_boundaries](../tests/test_template_library.py) | Kontroller at forskjellen mellom åpnet fil og beregnet tid er forståelig før lagring. |
| B06 | Timereditor og hendelser | Produkt · [test_all_slots_and_template_save](../tests/test_lovelace.py) · Produkt · [test_template_limits](../tests/test_template_library.py) | Prøv hele hendelsesvelgeren og les forklaringene for hver referanse og begge pausevalg. |
| B07 | Redigering under valgt rad | Produkt · [test_frozen](../tests/test_edition_archive.py) · Modell · [test_template](../tools/test_edition2.py) | Prøv alle felt, lange trinn, vedlegg og bytte av rad uten å miste kladd i HA. |
| B08 | Fasebytte, tilbake og nytt forsøk | Produkt · [test_bounce_and_restart_phase](../tests/test_lovelace.py) · Produkt · [test_views](../tests/test_edition_archive.py) · Modell · [test_minute_grid](../tools/test_dashboard.py) | Kontroller avbryt i bekreftelsesdialogen og synlig fasehistorikk. |
| B09 | Minuttruter og overtid | Produkt · [test_clock](../tests/test_edition_archive.py) · Modell · [test_minute_grid](../tools/test_dashboard.py) · Modell · [test_minutes](../tests/test_operator.py) | Bekreft radbredde, lesbarhet og kontrast i begge HA-temaer. |
| B10 | Neste fasepunkt og frist | Produkt · [test_views](../tests/test_edition_archive.py) · Produkt · [test_clock](../tests/test_edition_archive.py) · Modell · [test_heading_and_points](../tools/test_dashboard.py) · Modell · [test_next_and_list](../tests/test_operator.py) | Se overgang ved null, lang punkttekst og tomtilstand på fysisk skjerm. |
| B11 | Symboler og rekkefølge i punktlisten | Produkt · [test_views](../tests/test_edition_archive.py) · Produkt · [test_clock](../tests/test_edition_archive.py) · Modell · [test_heading_and_points](../tools/test_dashboard.py) · Modell · [test_next_and_list](../tests/test_operator.py) | Prøv samtidig forfall, mange åpne punkter og lange beskrivelser på mobil. |
| B12 | Riktig mål for bekreftelse | Produkt · [test_bounce_and_restart_phase](../tests/test_lovelace.py) · Produkt · [test_views](../tests/test_edition_archive.py) · Modell · [test_confirm_target](../tests/test_operator.py) | Kontroller at operatøren ser hvilket manuelt punkt som faktisk ble kvittert ut. |
| B13 | Fasepunktkommentar og kvittering | Produkt · [test_innmesk_json_restore](../tests/test_lovelace.py) · Produkt · [test_clock](../tests/test_edition_archive.py) · Modell · [test_notes_and_clock](../tools/test_dashboard.py) · Modell · [test_comment_receipt](../tests/test_operator.py) | Gjenta med neste, forrige og tom tekst ved nytt faseforsøk. |
| B14 | Pause, tidsstyring og aktive timere | Produkt · [test_ipl_original_sensors](../tests/test_lovelace.py) · Produkt · [test_paused](../tests/test_edition_archive.py) · Modell · [test_notes_and_clock](../tools/test_dashboard.py) · Modell · [test_pause](../tests/test_operator.py) | Følg veksling av status, lokal sluttid og timerstart etter flyttet fase i HA. |
| B15 | Kommandoresultat og siste rapport | Produkt · [test_bounce_and_restart_phase](../tests/test_lovelace.py) · Produkt · [test_frozen](../tests/test_edition_archive.py) · Modell · [test_notes_and_clock](../tools/test_dashboard.py) · Modell · [test_confirm_target](../tests/test_operator.py) | Åpne korrekt rapport i ny fane og avbryt avslutning uten at klokken stopper. |
| B16 | Avslutning, klargjøring og sperrer | Produkt · [test_template_session_isolation](../tests/test_template_library.py) · Produkt · [test_storage_and_finish](../tests/test_lovelace.py) · Produkt · [test_journal_failure_and_corruption](../tests/test_lovelace.py) · Produkt · [test_frozen](../tests/test_edition_archive.py) · Modell · [test_layout](../tools/test_dashboard.py) | Se sluttkort og sperret editor frem til klargjøring. Prøv aktiv vei til feildetaljer. |
| B17 | Ordinær og historisk rapport | Produkt · [test_bounce_and_restart_phase](../tests/test_lovelace.py) · Produkt · [test_report_names_against_existing_writer](../tools/test_edition2.py) · Produkt · [test_frozen](../tests/test_edition_archive.py) | Sammenlign innhold med journal etter endring av originaltemplate. Navneprøven erstatter HTML-innholdet. |
| B18 | Prosedyrevisning under brygging | Produkt · [test_frozen](../tests/test_edition_archive.py) | Åpne bilde, PDF og video over en frist og i pause. Sjekk tid, bekreftelser og fase i HA. |
| B19 | Sesjonskopi og egne vedlegg | Produkt · [test_frozen](../tests/test_edition_archive.py) · Produkt · [test_zip](../tests/test_edition_archive.py) · Modell · [test_scope](../tools/test_edition2.py) | Prøv reell kopiering, korrekt forsøksnummer og gjenbruk fra en avsluttet sesjon. |
| B20 | Systemkontroll, meldinger og arkiv | Produkt · [test_storage_and_finish](../tests/test_lovelace.py) · Produkt · [test_views](../tests/test_edition_archive.py) · Produkt · [test_maintenance](../tests/test_edition_archive.py) · Produkt · [test_pointer](../tests/test_edition_archive.py) · Modell · [test_original_dashboard](../tests/test_lovelace.py) | Kontroller utvidbare rader, feildetaljer, filtrering og sikker opprydding i den nye visningen. |
| B21 | Omstart, nedetid og skadet journal | Produkt · [test_innmesk_json_restore](../tests/test_lovelace.py) · Produkt · [test_journal_failure_and_corruption](../tests/test_lovelace.py) · Produkt · [test_clock](../tests/test_edition_archive.py) · Produkt · [test_paused](../tests/test_edition_archive.py) · Produkt · [test_damage](../tests/test_edition_archive.py) · Produkt · [test_pointer](../tests/test_edition_archive.py) · Modell · [test_deadline_during_restart](../tests/test_operator.py) · Modell · [test_pointer](../tools/test_edition2.py) · Modell · [test_torn_operation](../tools/test_edition2.py) · Modell · [test_invalid_complete_line](../tools/test_edition2.py) | Prøv strømbrudd og full HA-omstart med fysisk lagring på isolert kopi. Kontroller sikkerhetskopi ved filtap. |
| B22 | Bibliotek, opphav og aktiv sesjon | Produkt · [test_identity_and_selection](../tests/test_versions.py) · Produkt · [test_export_lock_purge](../tests/test_versions.py) · Produkt · [test_template_conflict_and_delete](../tests/test_template_library.py) | Prøv kladd, sletting og samtidige endringer i to reelle HA-nettlesere. |
| B23 | Versjonsarkiv og historikk | Produkt · [test_export_lock_purge](../tests/test_versions.py) · Produkt · [test_identity_and_selection](../tests/test_versions.py) · Produkt · [test_deviations](../tests/test_versions.py) | Kontroller datofilter over døgnskifte og plassbehov ved store videofiler. |
| B24 | Filavvik, retting og teknisk eksport | Produkt · [test_deviations](../tests/test_versions.py) · Produkt · [test_missing_changed](../tests/test_versions.py) · Produkt · [test_technical_export](../tests/test_versions.py) · Produkt · [test_zip](../tests/test_edition_archive.py) | Prøv på kopi av berørte mapper og kontroller diagnostikk før deling. |
| B25 | Prosedyrebilde og vedlegg på fasepunktet | Produkt · [test_attachment_order](../tests/test_versions.py) · Produkt · [test_deviations](../tests/test_versions.py) | Kontroller rekkefølge, bilder, medieavspilling og berøring på bryggerens utstyr. |

## Bakgrunn for hvert krav

Dette er utvalgte forbindelser til [kilderegisteret](revisjon.md). Eldre ordlyd kan være erstattet ved senere [beslutninger](D01.md).

| ID | Kilder fra den opprinnelige løsningen |
|---|---|
| B01 | HA-BRUK-001, HA-BRUK-003, HA-BRUK-005, HA-BRUK-006, HA-STR-002, HA-BRY-001, HA-NF-005 |
| B02 | HA-LIV-002, HA-LIV-007, HA-SLU-001, HA-SLU-002, NR-EDIT-005, NR-RES-005 |
| B03 | HA-TPL-002, HA-TPL-005, HA-TPL-006, HA-TPL-007, NR-EDIT-003, NR-SAVE-002, NR-SAVE-005 |
| B04 | HA-FAS-003, HA-FAS-004, HA-RED-002, HA-RED-004, NR-TPL-013, NR-TPL-015, NR-TPL-016 |
| B05 | NR-TPL-012, NR-TPL-022, NR-TPL-023 |
| B06 | HA-HEN-002, HA-HEN-003, HA-HEN-004, HA-HEN-005, NR-TPL-025, NR-TPL-029, NR-TPL-033 |
| B07 | Ny funksjon i utgave 2 |
| B08 | HA-TL-001, HA-TL-002, HA-TL-003, HA-TL-004, HA-TL-005, NR-FAS-003, NR-FAS-004, NR-FAS-005 |
| B09 | HA-TL-006, HA-TL-007, NR-TID-001 |
| B10 | HA-PKT-001, HA-PKT-002, HA-PKT-003, NR-PKT-003, NR-PKT-004 |
| B11 | HA-PKT-004, HA-PKT-005, NR-PKT-001, NR-PKT-002, NR-PKT-008 |
| B12 | HA-PKT-001, NR-PKT-003, NR-PKT-005 |
| B13 | HA-PKT-006, HA-PKT-007, HA-PKT-008, NR-PKT-006, NR-PKT-007 |
| B14 | HA-TID-001, HA-TID-002, HA-TID-003, HA-TID-004, NR-TID-002, NR-TID-003, NR-TID-004, NR-TID-005 |
| B15 | HA-TID-005, HA-TID-006, HA-RAP-002, HA-RAP-004, HA-RAP-005, NR-RAP-001 |
| B16 | HA-LIV-003, HA-LIV-004, HA-LIV-005, HA-LIV-006, HA-SLU-003, NR-CMD-008, NR-CMD-009 |
| B17 | HA-RAP-003, HA-RAP-007, NR-RAP-003, NR-RAP-008, NR-RAP-009, NR-RAP-010, NR-RAP-011 |
| B18 | Ny funksjon i utgave 2 |
| B19 | Ny funksjon i utgave 2 |
| B20 | HA-SYS-001, HA-SYS-002, HA-SYS-003, HA-SYS-004, HA-SYS-005, HA-SYS-006, HA-SYS-007, HA-SYS-008, HA-SYS-009, HA-TEK-001, HA-FEIL-004 |
| B21 | NR-RES-006, NR-RES-007, NR-RES-008, NR-PKT-003, NR-LOG-006 |
| B22 | HA-TPL-002, NR-SAVE-005 |
| B23 | NR-SAVE-002 |
| B24 | HA-TEK-001, HA-FEIL-004 |
| B25 | Ny funksjon i utgave 2 |
