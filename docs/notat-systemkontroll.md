# Kan dokumentasjonen brukes i systemkontrollen?

[Vurderingsnotat 15.12.2026](README.md) · **Forslag, ikke vedtatte krav.** Ingen endring i datamodellen eller i drift.

> Oppfølging: [AP4a](D16.md) innfører deler av forslaget i designkildene og kontrollverktøyene. Dette notatet beskriver utgangspunktet AP3.1-1. Ingen driftskontroll er installert.

**Ja.** La dokumentasjonen fortelle oss hva systemet skal gjøre, og la en uavhengig kontroll vise hva det faktisk gjør. Behold én original per opplysning. Bruk SQL til å stille kontrollspørsmål på tvers av kildene, uten å flytte alle tekster og tester inn i hver brukers bryggedatabase.

## Slik gjør Gjæringsassistenten det

Gjennomgangen gjelder [kildeversjon 0ac705c](https://github.com/stboee/gjaeringsassistent/blob/0ac705c29e21571c0b2a8adcf27c5b68af0fe553/docs/00-DOKUMENTKART-OG-STATUS.md#L69-L98), ikke en inspeksjon av eierens installerte MariaDB. Kildene går **begge veier**:

| Opplysning | Original og avledet bruk |
|---|---|
| Struktur og fagregler | SQL definerer tabeller og registre. [Dokumentbygget](https://github.com/stboee/gjaeringsassistent/blob/0ac705c29e21571c0b2a8adcf27c5b68af0fe553/tools/build_docs.py#L145-L195) leser regeldata fra SQL, lager lesbare utdrag og gjengir Markdown som HTML. |
| Krav og beslutninger | [Katalogbygget](https://github.com/stboee/gjaeringsassistent/blob/0ac705c29e21571c0b2a8adcf27c5b68af0fe553/tools/build_verification_registry.py#L13-L90) leser Markdown 01–04 og 14 samt strukturerte testkoblinger. Det lager blant annet [SQL for installasjon](https://github.com/stboee/gjaeringsassistent/blob/0ac705c29e21571c0b2a8adcf27c5b68af0fe553/sql/24-verification-metadata-seed.sql) og et inspeksjonsuttrekk. En [egen prøve](https://github.com/stboee/gjaeringsassistent/blob/0ac705c29e21571c0b2a8adcf27c5b68af0fe553/tests/verify-verification-model.py#L92-L100) sammenligner kravene i de to utgavene, inkludert ordlyd og kildereferanse. |
| Avhengigheter | [Funksjoner og informasjonsobjekter](https://github.com/stboee/gjaeringsassistent/blob/0ac705c29e21571c0b2a8adcf27c5b68af0fe553/sql/00-template-schema.sql#L114-L144) kobles med navngitte roller. [SQL-visningen for mangler](https://github.com/stboee/gjaeringsassistent/blob/0ac705c29e21571c0b2a8adcf27c5b68af0fe553/sql/20-views.sql#L822-L856) finner funksjoner uten avhengigheter og objekter uten påkrevd produsent eller mottaker. |
| Manglende verdier | [Feltregler](https://github.com/stboee/gjaeringsassistent/blob/0ac705c29e21571c0b2a8adcf27c5b68af0fe553/sql/00-template-schema.sql#L1071-L1087) skiller blant annet mellom «ikke ennå», «ikke aktuelt» og «utilgjengelig». [Kolonnekatalogen](https://github.com/stboee/gjaeringsassistent/blob/0ac705c29e21571c0b2a8adcf27c5b68af0fe553/sql/20-views.sql#L3633-L3639) sammenholder metadata og det faktiske skjemaet. |
| Drift | [Teknisk](https://github.com/stboee/gjaeringsassistent/blob/0ac705c29e21571c0b2a8adcf27c5b68af0fe553/docs/19-TEKNISK-FANE-OG-DRIFTSMELDINGER.md#L40-L46) skiller definisjon og forventning fra kjøring og resultat. [Tabellene](https://github.com/stboee/gjaeringsassistent/blob/0ac705c29e21571c0b2a8adcf27c5b68af0fe553/sql/10-runtime-schema.sql#L1381-L1496) gjør det mulig å vise hva som ble kontrollert og når. |

**Begrensning:** En kobling til «Rapport» viser planlagt bruk. Den beviser ikke at rapporten faktisk leser et bestemt felt. Det krever kontroll av mottakerkoden og en prøve der forskjellen kan observeres.

## Hva HA Brewday allerede har

I [AP3.1-1](https://github.com/stboee/ha-brewday/commit/410c7b64dea08e8f20c61a969af4eefb122754ff) eier [SQL](../spec/storage.sql) skjemaet, [YAML](../spec/requirements.yaml) krav og prøver, og [JSON Schema](../spec/contracts.schema.json) meldingsformatene. [Designkontrollen](../tools/design.py) sammenligner genererte lesesider med kildene. [D14e](D14e.md) gir feltformål, men produsent og mottaker angis samlet for en tabell. [K04 og K06](D10.md) krever at faktisk bruk etterprøves når koden finnes.

Ved å opprette skjemaet i en tom SQLite-database i minnet fant jeg 26 tabeller, 162 felt, 26 fremmednøkler (sammensatte telt én gang), 56 triggere og to visninger. **27 felt utenfor primærnøkler tillater NULL** etter kolonnedefinisjonen. Dette er kandidater for presisering, ikke 27 feil. Andre regler kan kreve en verdi i bestemte situasjoner.

| Felt | Når er tomt riktig? | Hva må kontrollen skille fra dette? |
|---|---|---|
| `messages.resolved_ms` | Meldingen er ikke friskmeldt ennå. | Et faktisk tidspunkt for friskmelding. |
| `media_assets.session_id` | Mediet er en felles prosedyre. | Et privat bilde skal ha en sesjonseier. |
| `events.due_ms` ved omstart | Ingen relevant frist når `relation = none`. | Forfall akkurat nå har en frist og avvik 0, ikke ukjent avvik. |

**Kontrollforsøk:** To skjemaer ble opprettet i minnet med én forskjell: `WHEN 0` på `immutable_event`. Da kan ikke triggeren avvise en oppdatering av journalen. Alle antall og navn var like. Sammenligning av definisjonene i `sqlite_schema` fant den ene endringen. Dette var en isolert sammenligning, ikke en test av en ferdig systemkontroll. Antall alene er altså ikke et akseptansekriterium.

## Anbefalt rekkefølge

1. **Før integrasjonskode:** Gi de relevante feltene en maskinlesbar forklaring på fravær og eventuelle vilkår. Koble produsent, felt, mottaker, bruk og krav-ID der tabellnivå ikke er presist nok. Generer lesetabeller og eventuelt en søkbar SQL-katalog i en midlertidig byggedatabase fra samme kilder. Avvis ukjente felt, manglende koblinger og foreldede dokumenter. Ikke vedlikehold en ekstra kravliste i SQL.
2. **Ved første fungerende motor og panel:** La integrasjonen ha en versjonsbundet beskrivelse av forventet skjema, uavhengig av databasen den kontrollerer. Sammenlign faktisk versjon, kolonner, nøkler, begrensninger, visninger og triggere med riktig versjon. Håndter kjente migreringer særskilt. En tilbakeført database kan ikke alene avgjøre om den passer til koden som åpner den.
3. **Under Teknisk:** Vis kontroll-ID, tidspunkt, forventet og observert verdi, konsekvens og anbefalt tiltak. Skill mellom «OK», «avvik» og «ikke kontrollert». Et utilgjengelig lager må kunne rapporteres uten at feilen først må lagres i det. Kontroll er lesing, ikke automatisk reparasjon.
4. **Ved produktprøver:** Knytt hvert resultat til krav, test, kildeversjon, miljø og bevis. Hold byggkontroll, helsetilstand nå og godkjent funksjon i HA atskilt. Vellykket systemkontroll skal ikke lukke åpne rader i [D10](D10.md).

## Forslag til første prøve: omstart med og uten frist

Bruk [J03/J04](D03.md), [Gjenoppretting i D06](D06.md) og [beregningsreglene i D14e](D14e.md). Spor `events.at_ms` og `events.due_ms` til `delta_ms` i meldingen. Avviket beregnes fra journalen, det skal ikke opprettes en ekstra databasekolonne for å dokumentere det.

| Prøve | Forventet resultat |
|---|---|
| 7:43 igjen, 126 s nedetid uten pause | Avvik −337 000 ms. Vis 5:37 til samme punkt. |
| Oppstart på fristen for et åpent manuelt punkt | Avvik 0. Punktet venter på bekreftelse. |
| Ingen relevant fasepunktfrist | Avvik er `null`. Vis «Ingen fasepunkt», ikke 0:00. |
| Fjern en påkrevd mottaker i en testkopi av katalogen | Bygget skal navngi den manglende koblingen. |
| Behold koblingen, men la en testmottaker ignorere avviket | Katalogen kan fortsatt være gyldig. En prøve av synlig resultat skal feile. |

Det siste paret viser hvorfor vi trenger begge deler: SQL kan kontrollere sammenhengen i beskrivelsen, mens funksjonsprøven kontrollerer at operatøren får riktig informasjon.
