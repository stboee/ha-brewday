# Hvordan forslaget skal prøves

[Dokumentkart](README.md) · [En prøverad per krav](D10.md)

«Fra P1» betyr at en funksjon begynner der. For eksempel må gjenopptak fungere i P1 selv om kontroll av ferdig HTML venter til P5. Ingen krav markeres ferdig før også senere deler er prøvd. En skjematest sjekker felter, ikke faktisk utfall.

| Port | Forløp | Nødvendig bevis |
|---|---|---|
| P1 – gjennomgående forsøk | Installasjon og oppdatering via Marketplace, import av IPL, ren og endret template, to klienter, notat, tidlig punkt uten dialog og dobbelttrykk, 7:43 → 5:37, pause og ny omstart, avslutning og deaktivere | J03–J04 med simulert tid og HA-omstart med målte klokker. Verifiser før/etter i kontrollert test og at gammel løsning er upåvirket. |
| P2 – robusthet | A → B → A, samtidig bekreftelse, forfall i nedetid, timerpar, sen og tapt kvittering, feil ved lagring, sikker reparasjon, avbrutt tilbakeføring og korrupsjon på kopier | Logg med revisjon, sekvens, riktig forsøk, avvist dobbelteffekt og data før/etter. Dokumentert gjenoppretting av backup. |
| P3 – bibliotek | Excel → integrasjon → JSON → ny import, også feil ark, ukjent referanse, 40 timere og samlet flytting av historikk | Sammenlign hele normaliserte modellen. Dokumenter ark, rad, felt og at biblioteket er uendret ved feil. |
| P4 – betjening | Gjennomfør kjerneflyt på telefon, nettbrett og PC, test stor editor, Teknisk og gammel klient | Operatørens observasjoner og skjermbilder i begge tema, verifiser at én klient aldri svarer på feil forsøk. |
| P5 – rapport | Gjentatte forsøk, pause, tidsskifte, avbrudd, restart, historikk, rapportfeil og administrativ sletting på testkopier | Sammenlign tabeller, tidsregel og innhold med hendelsene. En annen journal må ikke endres. |
| Før produksjonsvalg | Ren utpakking, installasjon og oppdatering via Marketplace, tilbakeføring, langtidsprøve og hel bryggedag | Versjoner, commit, testresultater, åpen restliste og uttrykkelig beslutning. Ingen automatisk overgang fra gammel løsning. |

## P1a · isolert, syntetisk gjennomgang

For kjørte delprøver og åpne punkter, se [D13](D13.md). Bruk [D08a](D08a.md) som utvalg og [D10](D10.md) som forventning, ikke som beståttliste. Bruk samme lagrede IPL-revisjon gjennom ett forløp. Ved ny variant: start med ny syntetisk sesjon. Ta vare på koblingen mellom request_id, sesjon, revisjon og sekvens; ikke gi flere knapper samme ID.

| Prøve | Provokasjon | Må kunne observeres |
|---|---|---|
| Tilgang og livsløp | Feil bruker, gammelt panel, brudd og ny tilkobling | Ingen privat respons eller skriving uten tilgang. Ett nytt fullbilde og ingen ekstra state_restored. |
| Plan og kladd | Import, sjekk 1.0 → 2.1, vis revisjon, endre 150 til 42. La B starte før og etter registrert kladd i A. | Riktig vinner i begge rekkefølger. Prøv også lagre, forkast, avbryt, foreldet revisjon og tapt lagringssvar. Ingen stille tap. |
| Reserver start | Konkurrerende klient, simulert kopi, hver SC-rad ute av stand til å svare og skrivefeil etter grønt | Én eller ingen sesjon. Vis kontrollen fra akkurat dette forsøket. Ved rent varsel: tillat bare hvis alle sperrende kontroller består. |
| Operatør | Kommenter valgt punkt, bekreft neste tidlig, fysisk trykk ved 0/65/1999/2000 ms fra to klienter. Send samme ID på nytt, så med annet innhold. | Én effekt per godkjent mål. Ikke flytt vinduet på ignorert trykk. Ny fysisk knapp gir egen audit, identisk gjentakelse ingen ny rad. |
| Klokke | Prøv tidsforløpet nedenfor både med og uten pause. La en måling gå under pause, frys en annen. | Gjenoppretting med riktig fortegn og forsøk. Tid forskyves én gang. Bekreftelse i pause er sperret i panel og ved direkte kall. |
| Brudd og slutt | Bryt før og etter commit ved publisering, start, notat og avslutning. Fullfør siste fase i én variant, avslutt under pause i en annen. | Avstem etter [D05](D05.md). Ingen gjentatt effekt. Terminal hendelse sist, én pending-jobb per slutt. Åpne historikk uten mutasjon. |

**Feltbruk:** Følg minst ett normalt og ett avvist tilfelle per P1-operasjon. Knytt produsent, feltsti, mottaker, kodepunkt og prøve til samme versjon. Varier ett felt og påvis endret kontroll, lagret verdi eller visning. Eksempel: endre attempt uten å endre phase_id; mottakeren skal avvise før ny punkteffekt. «Registrert, men ikke observert» er åpent. Fullfør samme oppfølging for senere moduler når de bygges.

**P1b:** Prøvemål: HA Container 2026.12.2 med Marketplace. Kontroller at valgt forhåndsutgave, aktiv integrasjon og panel har samme versjon. Aldri installer fra main. Først etter egen tillatelse og demonstrert retrett på kopi: gjennomfør [D08](D08.md) på eierens eksisterende HA. Gjenta normalforløp, to klienter, kontrollert omstart med og uten pause og deaktivering. Ingen korrupsjon eller tvungne skrivebrudd på verten. Registrer faktisk tidsintervall og versjoner. Manglende installasjon eller oppdatering betyr åpen prøve, ikke dispensasjon.

**Kontroll av tidsprøve:** Sett en testklokke 463 s før forfall, les journalens siste kvitterte sekvens og noter kommentaren. Avanser 126 s uten motor. Ved ny oppstart forventes 337 s til samme punkt, lik sesjons-ID, forsøk, kommentar og én ny gjenoppretting, ingen systemknapp. Gjenta med pause, etter forfall og med to samtidige klienttilkoblinger. I reell HA brukes faktisk målt intervall og hele tidsstempler med ±1 s visningsavrunding, ikke en antatt omstartslengde.

**Vern ved administrasjon:** Bruk to syntetiske avsluttede brygg med samme template og et tredje aktivt. Vis at aktive brygg sperrer endrende vedlikehold. Etter avslutning: sammenlign ID-er, revisjoner, antall og sjekksummer før og etter hvert tiltak. Slett en rapport, kjør reparasjon og bekreft at den ikke gjenoppstår. Skjul så templaten, prøv å slette den refererte revisjonen (skal avvises), regenerer fra historikk, og slett til slutt bare én sesjon. Bevar originalen.

**Kopi og tilbakeføring (P2):** Bruk en isolert kopi A fra mellom to brygg. Endre alle datagrupper til B. Gjenopprett A og sammenlign også slettede rader, rapportbyte og innstillinger. Ingen blanding med B. Prøv med og uten frivillig eksport. Sperr ved pause, venting, uklar status og aktiv kilde eller aktivt mål. La Start konkurrere med begge operasjoner. Bryt før og etter bytte på testvolum: bekreft komplett A eller verifisert retur til B, ellers sperre. Se [D14d](D14d.md).

**Rapport (P5):** Last ned direkte fra arkivraden, åpne uten nett og sammenlign SHA-256 med originalen i lageret. Kontroller tidspunkt og ID ved sommertidsbytte og likt klokkeslett. Lag ny historisk utgave, kontroller at originalen fortsatt er identisk.

**Vedlegg (P2–P5):** Gjennomfør V01–V08, J15 og J16 i [D10](D10.md). Bruk forskjellig bilde av samme kobling i to planrevisjoner, besøk en fase to ganger og ta et privat foto i andre forsøk. Kontroller utgave, eier og SHA-256 ved omstart, eksport, ny import, sletting og full tilbakeføring. Kjør med og uten eksternt nett. Test visning, spoling, kamera, tilgangsavslag og lagring samtidig i HA. Skille mellom lagringsfeil, manglende støtte for avspilling og en utilgjengelig ekstern lenke skal være synlig.

**Bevis per prøve:** Krav-ID, test-ID, implementasjonsreferanse ved commit, testversjon, miljø, dato, forventet og faktisk resultat, status, operatør og lenke til anonymisert bevis. Før egne resultater for automatisert og manuell prøve. En feil krever ny prøve; fravær av bevis er åpent. Ikke lagre reelle bryggelogger i offentlig Git.

Gammel AKS-01 dekkes av leveransekontrollene. AKS-02 erstattes av A01–A03, AKS-03 av U02/U07, AKS-04 av J03/J04, AKS-05 av R01–R09, AKS-06 av B01–B11, AKS-07 av A07 og AKS-08 av A05. Dette er sporbarhet for planer, ingen overføring av testresultater.
