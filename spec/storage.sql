-- AP3.1: bare utprøving i tomt, privat lager. Feltregisteret i D14e leser kommentarene.
PRAGMA foreign_keys = ON;
PRAGMA recursive_triggers = ON;
PRAGMA journal_mode = DELETE;
PRAGMA synchronous = EXTRA;
BEGIN IMMEDIATE;
PRAGMA user_version = 3;

-- @ Plan | Bibliotek | Editor, start | B03 M01 | Stabil identitet også etter skjuling og rydding
CREATE TABLE templates (
    template_id TEXT PRIMARY KEY, -- Biblioteknøkkel, ikke filnavn
    visible INTEGER NOT NULL CHECK (visible IN (0,1)), -- Valgbar i biblioteket
    last_number INTEGER NOT NULL DEFAULT 0 CHECK (last_number >= 0) -- Høyeste tildelte revisjon, aldri reduser ved rydding
) STRICT;

-- @ Plan | Bibliotek, import | Start, eksport, rapport | S02 J12 | En publisert revisjon per template og nummer
CREATE TABLE template_revisions (
    rev_key TEXT PRIMARY KEY, -- Lokal nøkkel for alle definisjoner og sesjoner
    template_id TEXT NOT NULL REFERENCES templates ON DELETE RESTRICT, -- Stabil identitet i utveksling
    revision INTEGER NOT NULL CHECK (revision > 0), -- Nummer innen samme template
    saved_ms INTEGER NOT NULL CHECK (saved_ms >= 0), -- Opprinnelig lagringstid
    name TEXT NOT NULL CHECK (length(trim(name)) > 0), -- Navn ved publisering
    note TEXT NOT NULL, -- Fritekst på forsiden
    schema_version TEXT NOT NULL CHECK (schema_version='2.1'), -- Modellversjon for template
    UNIQUE (template_id,revision)
) STRICT;

-- @ Plan | Bibliotek | Motor, editor, rapport | B05 J12 | Fase-ID innen revisjon, rekkefølge er alternativ nøkkel
CREATE TABLE phases (
    rev_key TEXT NOT NULL REFERENCES template_revisions ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED, -- Eier av fasen
    phase_id INTEGER NOT NULL CHECK (phase_id > 0), -- Stabilt fasenummer
    order_id INTEGER NOT NULL CHECK (order_id > 0), -- Visnings- og kjørerekkefølge
    enabled INTEGER NOT NULL CHECK (enabled IN (0,1)), -- Om fasen inngår
    title TEXT NOT NULL CHECK (NOT enabled OR length(trim(title)) > 0), -- Fasenavn
    duration_min INTEGER NOT NULL CHECK (duration_min BETWEEN 0 AND 1440), -- Planlagte minutter
    PRIMARY KEY (rev_key,phase_id),
    UNIQUE (rev_key,order_id)
) STRICT;

-- @ Plan | Bibliotek | Motor, editor, rapport | B06 P01 | Punktnummer er lokalt for fase og revisjon
CREATE TABLE phase_points (
    rev_key TEXT NOT NULL, -- Eier av planen
    phase_id INTEGER NOT NULL, -- Fasen punktet tilhører
    point_id INTEGER NOT NULL CHECK (point_id > 0), -- Stabilt lokalt nummer
    enabled INTEGER NOT NULL CHECK (enabled IN (0,1)), -- Punktets eget aktivflagg
    priority INTEGER NOT NULL CHECK (priority > 0), -- Sortering ved likt forfall
    type TEXT NOT NULL CHECK (type IN ('activity','addition','measurement','control','warning')), -- Aktivitetstype
    name TEXT NOT NULL CHECK (NOT enabled OR length(trim(name)) > 0), -- Navn på punkt
    description TEXT NOT NULL, -- Instruks
    expected_value TEXT NOT NULL, -- Forventning som visningstekst, ikke en måleserie
    reference TEXT NOT NULL CHECK (reference IN ('phase_start','phase_end')), -- Tidsreferanse
    offset_min INTEGER NOT NULL CHECK (offset_min BETWEEN -1440 AND 1440), -- Signert forskyvning
    requires_confirmation INTEGER NOT NULL CHECK (requires_confirmation IN (0,1)), -- Manuell bekreftelse
    PRIMARY KEY (rev_key,phase_id,point_id),
    FOREIGN KEY (rev_key,phase_id) REFERENCES phases ON DELETE CASCADE
) STRICT;

-- @ Plan | Bibliotek | Tidsmotor, panel | T04 | Timer-ID innen revisjon, rekkefølge er alternativ nøkkel
CREATE TABLE timers (
    rev_key TEXT NOT NULL REFERENCES template_revisions ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED, -- Samme revisjon som ankrene
    timer_id INTEGER NOT NULL CHECK (timer_id > 0), -- Stabilt timernummer
    order_id INTEGER NOT NULL CHECK (order_id > 0), -- Visningsplass
    enabled INTEGER NOT NULL CHECK (enabled IN (0,1)), -- Måling aktivert
    text TEXT NOT NULL CHECK (NOT enabled OR length(trim(text)) > 0), -- Timerens navn
    mode TEXT NOT NULL CHECK (mode IN ('count_up','count_down')), -- Telleretning
    pause_behavior TEXT NOT NULL CHECK (pause_behavior IN ('continue','follow_pause')), -- Veggtid eller prosesstid
    PRIMARY KEY (rev_key,timer_id),
    UNIQUE (rev_key,order_id)
) STRICT;

-- @ Plan | Bibliotek | Tidsmotor, eksport | T01 T03 | Ett anker per side av timeren, alltid i samme revisjon
CREATE TABLE timer_anchors (
    rev_key TEXT NOT NULL, -- Felles revisjonsgrense
    timer_id INTEGER NOT NULL, -- Eier av ankeret
    side TEXT NOT NULL CHECK (side IN ('start','end')), -- Start eller slutt
    event TEXT NOT NULL, -- Navngitt hendelse for tidsberegning
    phase_id INTEGER, -- Null for brygghendelse
    point_id INTEGER, -- Kun ved punktanker
    offset_min INTEGER NOT NULL CHECK (offset_min BETWEEN -1440 AND 1440), -- Forskyvning i minutter
    PRIMARY KEY (rev_key,timer_id,side),
    FOREIGN KEY (rev_key,timer_id) REFERENCES timers ON DELETE CASCADE,
    FOREIGN KEY (rev_key,phase_id) REFERENCES phases ON DELETE CASCADE,
    FOREIGN KEY (rev_key,phase_id,point_id) REFERENCES phase_points ON DELETE CASCADE,
    CHECK ((event IN ('brew_start_actual','brew_end_effective','brew_end_actual')
             AND phase_id IS NULL AND point_id IS NULL)
        OR (event IN ('phase_start_planned','phase_start_actual','phase_end_effective','phase_end_actual')
             AND phase_id IS NOT NULL AND point_id IS NULL)
        OR (event IN ('phasepoint_due','phasepoint_reached','phasepoint_confirmed')
             AND phase_id IS NOT NULL AND point_id IS NOT NULL))
) STRICT;

-- Barn settes inn før revisjonsraden i samme transaksjon. Denne raden forsegler hele planen.
CREATE TRIGGER seal_plan BEFORE INSERT ON template_revisions
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=NEW.rev_key
    OR (template_id=NEW.template_id AND revision=NEW.revision))
 OR NOT EXISTS (SELECT 1 FROM phases WHERE rev_key=NEW.rev_key AND enabled=1)
 OR EXISTS (SELECT 1 FROM timers t WHERE t.rev_key=NEW.rev_key AND
    (SELECT count(*) FROM timer_anchors a WHERE a.rev_key=t.rev_key AND a.timer_id=t.timer_id)<>2)
 OR EXISTS (SELECT 1 FROM timer_anchors a JOIN timers t USING(rev_key,timer_id)
    LEFT JOIN phases p USING(rev_key,phase_id) LEFT JOIN phase_points i USING(rev_key,phase_id,point_id)
    WHERE a.rev_key=NEW.rev_key AND t.enabled AND (p.enabled=0 OR i.enabled=0))
BEGIN SELECT RAISE(ABORT,'incomplete plan'); END;

CREATE TRIGGER count_revision AFTER INSERT ON template_revisions
BEGIN UPDATE templates SET last_number=max(last_number,NEW.revision) WHERE template_id=NEW.template_id; END;
CREATE TRIGGER keep_number BEFORE UPDATE ON templates
WHEN NEW.last_number < OLD.last_number OR NEW.template_id<>OLD.template_id
BEGIN SELECT RAISE(ABORT,'identity or revision rollback'); END;
CREATE TRIGGER protect_current BEFORE DELETE ON template_revisions
WHEN EXISTS (SELECT 1 FROM templates WHERE template_id=OLD.template_id AND visible AND last_number=OLD.revision)
BEGIN SELECT RAISE(ABORT,'hide current template first'); END;
CREATE TRIGGER immutable_plan BEFORE UPDATE ON template_revisions
BEGIN SELECT RAISE(ABORT,'immutable revision'); END;

CREATE TRIGGER freeze_phases BEFORE INSERT ON phases
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=NEW.rev_key)
BEGIN SELECT RAISE(ABORT,'sealed plan'); END;
CREATE TRIGGER immutable_phases BEFORE UPDATE ON phases
BEGIN SELECT RAISE(ABORT,'immutable plan row'); END;
CREATE TRIGGER keep_phases BEFORE DELETE ON phases
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=OLD.rev_key)
BEGIN SELECT RAISE(ABORT,'delete revision only'); END;

CREATE TRIGGER freeze_phase_points BEFORE INSERT ON phase_points
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=NEW.rev_key)
BEGIN SELECT RAISE(ABORT,'sealed plan'); END;
CREATE TRIGGER immutable_phase_points BEFORE UPDATE ON phase_points
BEGIN SELECT RAISE(ABORT,'immutable plan row'); END;
CREATE TRIGGER keep_phase_points BEFORE DELETE ON phase_points
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=OLD.rev_key)
BEGIN SELECT RAISE(ABORT,'delete revision only'); END;

CREATE TRIGGER freeze_timers BEFORE INSERT ON timers
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=NEW.rev_key)
BEGIN SELECT RAISE(ABORT,'sealed plan'); END;
CREATE TRIGGER immutable_timers BEFORE UPDATE ON timers
BEGIN SELECT RAISE(ABORT,'immutable plan row'); END;
CREATE TRIGGER keep_timers BEFORE DELETE ON timers
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=OLD.rev_key)
BEGIN SELECT RAISE(ABORT,'delete revision only'); END;

CREATE TRIGGER freeze_timer_anchors BEFORE INSERT ON timer_anchors
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=NEW.rev_key)
BEGIN SELECT RAISE(ABORT,'sealed plan'); END;
CREATE TRIGGER immutable_timer_anchors BEFORE UPDATE ON timer_anchors
BEGIN SELECT RAISE(ABORT,'immutable plan row'); END;
CREATE TRIGGER keep_timer_anchors BEFORE DELETE ON timer_anchors
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=OLD.rev_key)
BEGIN SELECT RAISE(ABORT,'delete revision only'); END;

-- @ Brygg | Applikasjon, import | Journal, eksport, rapport | S01 S02 | Ingen skrivbar status eller ekstra plan
CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY, -- Bryggedagens identitet
    rev_key TEXT NOT NULL REFERENCES template_revisions ON DELETE RESTRICT, -- Uforanderlig plan brukt ved start
    timezone TEXT NOT NULL, -- IANA-sone ved start
    version TEXT NOT NULL -- Motorversjon ved start
) STRICT;

-- @ Brygg | Lager, validert import | Motor, rapport, eksport | J01 J05 P03 | Én hendelse per sekvens, fase og punkt er kontekst i fast plan
CREATE TABLE events (
    session_id TEXT NOT NULL REFERENCES sessions ON DELETE CASCADE, -- Journalens eier
    seq INTEGER NOT NULL CHECK (seq>0), -- Sammenhengende rekkefølge
    revision INTEGER NOT NULL CHECK (revision>0), -- Transaksjonsnummer innen brygg
    kind TEXT NOT NULL CHECK (kind IN ('started','phase_opened','phase_closed','paused','resumed','reached','confirmed','skipped','noted','state_restored','finished','aborted','interrupted','operator_action','diagnostic')), -- Hendelsestype
    at_ms INTEGER NOT NULL CHECK (at_ms>=0), -- Faktisk hendelsestid
    source TEXT NOT NULL CHECK (source IN ('operator','system')), -- Opprinnelse fra autentisert kontekst
    request_id TEXT, -- Korrelasjon til kommando, også i importert historikk
    phase_id INTEGER, -- Fase i den refererte revisjonen
    attempt INTEGER CHECK (attempt>0), -- Forsøk innen fase
    point_id INTEGER, -- Punkt i forsøket
    due_ms INTEGER CHECK (due_ms>=0), -- Justert frist på hendelsestidspunktet
    reason TEXT, -- Forklaring ved avvik eller lukking
    delayed INTEGER CHECK (delayed IN (0,1)), -- Automatisk forfall registrert i etterkant
    PRIMARY KEY (session_id,seq),
    CHECK ((seq=1)=(kind='started')),
    CHECK ((phase_id IS NULL)=(attempt IS NULL)),
    CHECK (point_id IS NULL OR phase_id IS NOT NULL),
    CHECK (kind NOT IN ('phase_opened','phase_closed','state_restored') OR phase_id IS NOT NULL),
    CHECK (kind NOT IN ('reached','confirmed','skipped','noted') OR (point_id IS NOT NULL AND due_ms IS NOT NULL)),
    CHECK ((kind='reached')=(delayed IS NOT NULL)),
    CHECK ((kind IN ('phase_closed','skipped','interrupted','diagnostic'))=(reason IS NOT NULL)),
    CHECK (kind<>'state_restored' OR (source='system' AND request_id IS NULL)),
    CHECK (kind<>'operator_action' OR (source='operator' AND request_id IS NOT NULL))
) STRICT;

CREATE UNIQUE INDEX point_result ON events(session_id,phase_id,attempt,point_id)
    WHERE kind IN ('reached','confirmed','skipped');
CREATE UNIQUE INDEX attempt_edge ON events(session_id,phase_id,attempt,kind)
    WHERE kind IN ('phase_opened','phase_closed');

-- Bare slutt som faktisk er siste hendelse. En tom journal gir aldri tillatelse til sletting.
CREATE VIEW terminal AS
SELECT session_id,seq,kind FROM events e WHERE kind IN ('finished','aborted','interrupted')
 AND seq=(SELECT max(seq) FROM events WHERE session_id=e.session_id);

CREATE VIEW open_sessions AS SELECT session_id FROM sessions
WHERE NOT EXISTS (SELECT 1 FROM terminal WHERE terminal.session_id=sessions.session_id);

CREATE TRIGGER one_open BEFORE INSERT ON sessions
WHEN EXISTS (SELECT 1 FROM open_sessions)
BEGIN SELECT RAISE(ABORT,'active or unresolved session'); END;
CREATE TRIGGER immutable_session BEFORE UPDATE ON sessions
BEGIN SELECT RAISE(ABORT,'immutable session'); END;
CREATE TRIGGER require_terminal BEFORE DELETE ON sessions
WHEN NOT EXISTS (SELECT 1 FROM terminal WHERE session_id=OLD.session_id)
 OR EXISTS (SELECT 1 FROM open_sessions)
BEGIN SELECT RAISE(ABORT,'missing terminal or active session'); END;

CREATE TRIGGER immutable_event BEFORE UPDATE ON events
BEGIN SELECT RAISE(ABORT,'immutable event'); END;
CREATE TRIGGER no_partial_delete BEFORE DELETE ON events
WHEN EXISTS (SELECT 1 FROM sessions WHERE session_id=OLD.session_id)
BEGIN SELECT RAISE(ABORT,'delete whole session only'); END;

-- @ Brygg | Operatør via motor | Rapport, panel | P04 | Kun hendelser av typen noted
CREATE TABLE point_notes (
    session_id TEXT NOT NULL, -- Journalnøkkel
    seq INTEGER NOT NULL, -- Notathendelsen
    note TEXT NOT NULL CHECK (length(trim(note))>0), -- Original kommentar
    PRIMARY KEY (session_id,seq),
    FOREIGN KEY (session_id,seq) REFERENCES events ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED
) STRICT;

-- @ Brygg | Motor | Teknisk, rapport | J04 | Én observasjon per omstart og sesjon
CREATE TABLE restorations (
    session_id TEXT NOT NULL, -- Journalnøkkel
    seq INTEGER NOT NULL, -- Gjenopprettingshendelsen
    boot_id TEXT NOT NULL, -- Identitet for oppstart
    source TEXT NOT NULL CHECK (source IN ('journal','reconciled_journal')), -- Kilde etter kontroll
    status TEXT NOT NULL CHECK (status IN ('running','paused','waiting_event','waiting_confirmation')), -- Observert tilstand
    elapsed_ms INTEGER NOT NULL CHECK (elapsed_ms>=0), -- Forløpt prosesstid ved omstart
    relation TEXT NOT NULL CHECK (relation IN ('next','previous','none')), -- Punktets forhold til tidspunktet
    version TEXT NOT NULL, -- Versjon som leste journalen
    PRIMARY KEY (session_id,seq),
    UNIQUE (session_id,boot_id),
    FOREIGN KEY (session_id,seq) REFERENCES events ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED
) STRICT;

-- @ Brygg | Applikasjon | Rapport, operatør | K03 K05 | Faktiske knappetrykk, ikke transportgjentakelser
CREATE TABLE operator_actions (
    session_id TEXT NOT NULL, -- Journalnøkkel
    seq INTEGER NOT NULL, -- Operatørhendelsen
    command TEXT NOT NULL CHECK (command IN ('start','pause','resume','next','back','confirm','note','end','emergency_end','report')), -- Logisk knapp
    outcome TEXT NOT NULL CHECK (outcome IN ('applied','rejected','ignored','failed')), -- Faktisk utfall
    PRIMARY KEY (session_id,seq),
    FOREIGN KEY (session_id,seq) REFERENCES events ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED
) STRICT;

CREATE TRIGGER validate_event BEFORE INSERT ON events
BEGIN
    SELECT RAISE(ABORT,'invalid continuation')
    WHERE NEW.seq<>(SELECT coalesce(max(seq),0)+1 FROM events WHERE session_id=NEW.session_id)
       OR EXISTS (SELECT 1 FROM terminal WHERE session_id=NEW.session_id)
       OR (NEW.seq=1 AND NEW.revision<>1)
       OR EXISTS (SELECT 1 FROM events WHERE session_id=NEW.session_id AND seq=NEW.seq-1
                  AND NEW.revision NOT BETWEEN revision AND revision+1);
    SELECT RAISE(ABORT,'wrong plan or point') WHERE NEW.phase_id IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM sessions s JOIN phases p USING(rev_key)
           WHERE s.session_id=NEW.session_id AND p.phase_id=NEW.phase_id AND p.enabled
             AND (NEW.point_id IS NULL OR EXISTS (SELECT 1 FROM phase_points i
                  WHERE i.rev_key=s.rev_key AND i.phase_id=p.phase_id AND i.point_id=NEW.point_id AND i.enabled
                  AND (NEW.kind<>'confirmed' OR i.requires_confirmation)
                  AND (NEW.kind<>'reached' OR NOT i.requires_confirmation))));
    SELECT RAISE(ABORT,'unknown attempt')
    WHERE NEW.phase_id IS NOT NULL AND NEW.kind<>'phase_opened'
      AND NOT EXISTS (SELECT 1 FROM events WHERE session_id=NEW.session_id AND phase_id=NEW.phase_id
                      AND attempt=NEW.attempt AND kind='phase_opened');
    SELECT RAISE(ABORT,'missing or unexpected detail')
    WHERE (NEW.kind='noted')<>EXISTS (SELECT 1 FROM point_notes WHERE session_id=NEW.session_id AND seq=NEW.seq)
       OR (NEW.kind='operator_action')<>EXISTS (SELECT 1 FROM operator_actions WHERE session_id=NEW.session_id AND seq=NEW.seq)
       OR (NEW.kind='state_restored')<>EXISTS (SELECT 1 FROM restorations WHERE session_id=NEW.session_id AND seq=NEW.seq)
       OR EXISTS (SELECT 1 FROM restorations WHERE session_id=NEW.session_id AND seq=NEW.seq
                   AND ((relation='none')<>(NEW.point_id IS NULL) OR (relation='none')<>(NEW.due_ms IS NULL)));
END;

CREATE TRIGGER seal_point_notes BEFORE INSERT ON point_notes
WHEN EXISTS (SELECT 1 FROM events WHERE session_id=NEW.session_id AND seq=NEW.seq)
BEGIN SELECT RAISE(ABORT,'sealed event'); END;
CREATE TRIGGER immutable_point_notes BEFORE UPDATE ON point_notes
BEGIN SELECT RAISE(ABORT,'immutable detail'); END;
CREATE TRIGGER keep_point_notes BEFORE DELETE ON point_notes
WHEN EXISTS (SELECT 1 FROM events WHERE session_id=OLD.session_id AND seq=OLD.seq)
BEGIN SELECT RAISE(ABORT,'delete whole session only'); END;

CREATE TRIGGER seal_restorations BEFORE INSERT ON restorations
WHEN EXISTS (SELECT 1 FROM events WHERE session_id=NEW.session_id AND seq=NEW.seq)
BEGIN SELECT RAISE(ABORT,'sealed event'); END;
CREATE TRIGGER immutable_restorations BEFORE UPDATE ON restorations
BEGIN SELECT RAISE(ABORT,'immutable detail'); END;
CREATE TRIGGER keep_restorations BEFORE DELETE ON restorations
WHEN EXISTS (SELECT 1 FROM events WHERE session_id=OLD.session_id AND seq=OLD.seq)
BEGIN SELECT RAISE(ABORT,'delete whole session only'); END;

CREATE TRIGGER seal_operator_actions BEFORE INSERT ON operator_actions
WHEN EXISTS (SELECT 1 FROM events WHERE session_id=NEW.session_id AND seq=NEW.seq)
BEGIN SELECT RAISE(ABORT,'sealed event'); END;
CREATE TRIGGER immutable_operator_actions BEFORE UPDATE ON operator_actions
BEGIN SELECT RAISE(ABORT,'immutable detail'); END;
CREATE TRIGGER keep_operator_actions BEFORE DELETE ON operator_actions
WHEN EXISTS (SELECT 1 FROM events WHERE session_id=OLD.session_id AND seq=OLD.seq)
BEGIN SELECT RAISE(ABORT,'delete whole session only'); END;

-- @ Rapport | Motor, rapportarbeider | Sluttvisning, drift | S08 J13 | En automatisk bestilling per avslutning
CREATE TABLE final_jobs (
    session_id TEXT PRIMARY KEY, -- Brygg som ble avsluttet
    through_seq INTEGER NOT NULL, -- Faktisk sluttsekvens
    state TEXT NOT NULL CHECK (state IN ('pending','ready','failed','removed')), -- Livsløp for automatisk rapport
    error_code TEXT CHECK (error_code IN ('invalid','conflict','forbidden','storage','unavailable','corrupt','version','limit')), -- Feilklasse ved failed
    error_message TEXT, -- Lesbar årsak ved failed
    CHECK ((state='failed')=(error_code IS NOT NULL) AND (state='failed')=(error_message IS NOT NULL)),
    FOREIGN KEY (session_id,through_seq) REFERENCES events ON DELETE CASCADE
) STRICT;

CREATE TRIGGER final_only BEFORE INSERT ON final_jobs
WHEN NEW.state<>'pending' OR NOT EXISTS
    (SELECT 1 FROM terminal WHERE session_id=NEW.session_id AND seq=NEW.through_seq)
BEGIN SELECT RAISE(ABORT,'requires terminal event'); END;
CREATE TRIGGER preserve_job BEFORE DELETE ON final_jobs
WHEN EXISTS (SELECT 1 FROM sessions WHERE session_id=OLD.session_id)
BEGIN SELECT RAISE(ABORT,'keep job until session deletion'); END;

-- @ Rapport | Rapportmotor | Arkiv, nedlasting | R06 R09 | Rapportidentitet er uavhengig av visningstid
CREATE TABLE reports (
    report_id TEXT PRIMARY KEY, -- Unik utgave, også ved likt klokkeslett
    session_id TEXT NOT NULL, -- Kildesesjon
    through_seq INTEGER NOT NULL, -- Siste inkluderte rad
    type TEXT NOT NULL CHECK (type IN ('interim','final','historical')), -- Underveis, slutt eller ny historisk utgave
    generated_ms INTEGER NOT NULL CHECK (generated_ms>=0), -- Felles genereringstid for arkiv, dokument og filnavn
    generator_version TEXT NOT NULL, -- Versjon som laget dokumentet
    digest TEXT NOT NULL CHECK (length(digest)=64 AND digest NOT GLOB '*[^0-9a-f]*'), -- SHA-256 av opprinnelige byte
    html BLOB NOT NULL CHECK (length(html)>0), -- Selvstendig UTF-8-dokument, aldri motorens kilde
    FOREIGN KEY (session_id,through_seq) REFERENCES events ON DELETE CASCADE
) STRICT;

CREATE UNIQUE INDEX one_final ON reports(session_id) WHERE type='final';
CREATE TRIGGER report_scope BEFORE INSERT ON reports
WHEN (NEW.type='final' AND NOT EXISTS (SELECT 1 FROM final_jobs WHERE session_id=NEW.session_id
        AND through_seq=NEW.through_seq AND state='pending'))
  OR (NEW.type='historical' AND (EXISTS (SELECT 1 FROM open_sessions) OR NOT EXISTS
        (SELECT 1 FROM terminal WHERE session_id=NEW.session_id AND seq=NEW.through_seq)))
  OR (NEW.type='interim' AND EXISTS (SELECT 1 FROM terminal
        WHERE session_id=NEW.session_id AND seq<=NEW.through_seq))
BEGIN SELECT RAISE(ABORT,'wrong report boundary'); END;
CREATE TRIGGER immutable_report BEFORE UPDATE ON reports
BEGIN SELECT RAISE(ABORT,'new report required'); END;
CREATE TRIGGER job_transition BEFORE UPDATE ON final_jobs
WHEN NEW.session_id<>OLD.session_id OR NEW.through_seq<>OLD.through_seq
 OR NOT ((OLD.state='pending' AND NEW.state IN ('failed','ready'))
         OR (OLD.state='failed' AND NEW.state='pending')
         OR (OLD.state='ready' AND NEW.state='removed'))
 OR (NEW.state='ready')<>EXISTS (SELECT 1 FROM reports WHERE session_id=NEW.session_id AND type='final')
BEGIN SELECT RAISE(ABORT,'invalid job transition'); END;
CREATE TRIGGER on_final AFTER INSERT ON reports WHEN NEW.type='final'
BEGIN UPDATE final_jobs SET state='ready' WHERE session_id=NEW.session_id; END;
CREATE TRIGGER removed_final AFTER DELETE ON reports WHEN OLD.type='final'
BEGIN UPDATE final_jobs SET state='removed' WHERE session_id=OLD.session_id; END;

-- @ Drift | Applikasjon | Duplikatkontroll, svar | K02 | En mottakskvittering per global forespørsel
CREATE TABLE command_receipts (
    request_id TEXT PRIMARY KEY, -- Stabil nøkkel ved ny sending
    actor_key TEXT NOT NULL, -- Ugjennomsiktig operatørbinding
    request_hash TEXT NOT NULL CHECK (length(request_hash)=64 AND request_hash NOT GLOB '*[^0-9a-f]*'), -- Innholdsavtrykk, ikke kommando
    result TEXT NOT NULL CHECK (result IN ('applied','rejected','ignored','failed')), -- Opprinnelig resultat
    resource_id TEXT, -- Historisk svar-ID, ikke levende objektreferanse
    revision INTEGER CHECK (revision>0), -- Bekreftet revisjon ved svaret
    error_code TEXT CHECK (error_code IN ('invalid','conflict','forbidden','storage','unavailable','corrupt','version','limit')), -- Feilklasse
    error_message TEXT, -- Renset forklaring uten forespørselsinnhold
    error_path TEXT, -- Feltsti ved valideringsfeil
    error_sheet TEXT, -- Ark ved Excel-feil
    error_row INTEGER CHECK (error_row>0), -- Rad fra 1
    error_column TEXT, -- Kolonnereferanse
    CHECK ((result IN ('failed','rejected'))=(error_code IS NOT NULL)
        AND (error_code IS NULL)=(error_message IS NULL)),
    CHECK (error_code IS NOT NULL OR coalesce(error_path,error_sheet,error_row,error_column) IS NULL)
) STRICT;

-- @ Drift | Drift | Teknisk, eksport | H02 M10 | En melding med eventuell rettetid
CREATE TABLE messages (
    message_id TEXT PRIMARY KEY, -- Stabil meldingsnøkkel
    at_ms INTEGER NOT NULL CHECK (at_ms>=0), -- Observert tid
    level TEXT NOT NULL CHECK (level IN ('info','warning','error')), -- Alvorlighet
    source TEXT NOT NULL, -- Ansvarlig modul
    message TEXT NOT NULL, -- Lesbar driftsmelding
    resolved_ms INTEGER CHECK (resolved_ms>=0) -- Tidspunkt for friskmelding
) STRICT;

-- @ Drift | Administrator | Rapportopprydding, eksport | M05 R07 | Høyst én rad med eksplisitte valg
CREATE TABLE preferences (
    singleton INTEGER PRIMARY KEY CHECK (singleton=1), -- Fast nøkkel, ingen generisk innstillingstabell
    default_keep INTEGER NOT NULL DEFAULT 100 CHECK (default_keep>0) -- Foreslått antall rapporter ved manuell rydding
) STRICT;

-- @ Drift | Lager | Teknisk, kopikontroll | M06 | En rad per verifisert eksport, aldri en kopi av selve databasen
CREATE TABLE backup_history (
    backup_id TEXT PRIMARY KEY, -- Identitet på kopien
    created_ms INTEGER NOT NULL CHECK (created_ms>=0), -- Kopitidspunkt
    data_version INTEGER NOT NULL CHECK (data_version>0), -- Lagerversjon da kopien ble laget
    integration_version TEXT NOT NULL, -- Kodeversjon ved kopiering
    size_bytes INTEGER NOT NULL CHECK (size_bytes>0), -- Kopiens størrelse
    digest TEXT NOT NULL CHECK (length(digest)=64 AND digest NOT GLOB '*[^0-9a-f]*') -- SHA-256 målt etter lukking
) STRICT;

-- @ Drift | Drift | Teknisk | J10 M08 | En utført vedlikeholdsoperasjon, ikke midlertidig plan
CREATE TABLE maintenance_operations (
    request_id TEXT PRIMARY KEY, -- Operasjonens identitet
    action TEXT NOT NULL CHECK (action IN ('repair','delete','prune','reset','import','restore','revert','hide','purge_revision')), -- Utført handling
    scope TEXT NOT NULL CHECK (scope IN ('templates','sessions','reports','messages','settings','backup','system','media')), -- Berørt gruppe
    at_ms INTEGER NOT NULL CHECK (at_ms>=0) -- Avgjørelsestid
) STRICT;

-- @ Drift | Drift | Teknisk | M08 M09 | Ett utfall per berørt objekt eller kontroll
CREATE TABLE maintenance_results (
    request_id TEXT NOT NULL REFERENCES maintenance_operations ON DELETE CASCADE, -- Eieroperasjon
    ordinal INTEGER NOT NULL CHECK (ordinal>0), -- Nummer innen operasjonen
    code TEXT NOT NULL, -- Funnkode
    target TEXT, -- Historisk objekt-ID, ikke levende referanse
    state TEXT NOT NULL CHECK (state IN ('ok','proposed','repaired','manual','blocked','failed','unchanged','applied')), -- Utfallet
    detail TEXT NOT NULL, -- Lesbar begrunnelse
    PRIMARY KEY (request_id,ordinal)
) STRICT;

-- @ Drift | Skjemaforvaltning | Oppgradering, drift | A07 | En fullført oppgradering per dataversjon
CREATE TABLE schema_migrations (
    data_version INTEGER PRIMARY KEY CHECK (data_version>0), -- Resulterende dataversjon
    applied_ms INTEGER NOT NULL CHECK (applied_ms>=0), -- Tidspunkt for publisering av skjema
    integration_version TEXT NOT NULL -- Kodeversjon som gjennomførte oppgraderingen
) STRICT;

-- @ Mediebibliotek | Bibliotek, foto, import | Medievelger, tilgang, opprydding | V02 V04 V06 | Privat eier bare for et sesjonsfoto
CREATE TABLE media_assets (
    media_id TEXT PRIMARY KEY, -- Stabil identitet, aldri en sti
    session_id TEXT REFERENCES sessions ON DELETE CASCADE, -- Null for prosedyre, ellers eier av privat foto
    name TEXT NOT NULL CHECK (length(trim(name))>0), -- Internt biblioteknavn, ikke historisk visningstekst
    last_number INTEGER NOT NULL DEFAULT 0 CHECK (last_number>=0), -- Høyeste tildelte revisjon, behold ved rydding
    FOREIGN KEY (session_id,media_id) REFERENCES note_media(session_id,media_id)
       ON DELETE NO ACTION DEFERRABLE INITIALLY DEFERRED
) STRICT;

-- @ Mediebibliotek | Bibliotek, foto, import | Privat lesing, kontroll, eksport | V02 V03 J11 J15 | Én uforanderlig original eller ekstern adresse
CREATE TABLE media_revisions (
    media_id TEXT NOT NULL REFERENCES media_assets ON DELETE CASCADE, -- Mediets identitet
    revision INTEGER NOT NULL CHECK (revision>0), -- Publisert nummer, ikke gjeldende-peker
    saved_ms INTEGER NOT NULL CHECK (saved_ms>=0), -- Lagringstid i UTC
    filename TEXT CHECK (length(trim(filename))>0 AND instr(filename,'/')=0 AND instr(filename,char(92))=0), -- Opprinnelig filnavn uten mappe, aldri brukt som sti
    mime TEXT CHECK (mime IN ('image/jpeg','image/png','image/webp','application/pdf','video/mp4','video/webm')), -- Kontrollert innholdstype
    digest TEXT CHECK (length(digest)=64 AND digest NOT GLOB '*[^0-9a-f]*'), -- SHA-256 av originalbyte
    content BLOB, -- Kun lokal original, størrelse avledes av byteantall
    url TEXT, -- Kun ekstern HTTPS-adresse, ingen nedlasting i motoren
    PRIMARY KEY (media_id,revision),
    CHECK ((url IS NULL AND filename IS NOT NULL AND mime IS NOT NULL AND digest IS NOT NULL
            AND content IS NOT NULL AND length(content) BETWEEN 1 AND
              CASE WHEN mime IN ('video/mp4','video/webm') THEN 268435456 ELSE 16777216 END)
        OR (url IS NOT NULL AND length(url)>8 AND substr(url,1,8)='https://'
            AND filename IS NULL AND mime IS NULL AND digest IS NULL AND content IS NULL))
) STRICT;

CREATE TRIGGER keep_media_identity BEFORE UPDATE ON media_assets
WHEN NEW.session_id IS NOT OLD.session_id OR NEW.media_id<>OLD.media_id OR NEW.last_number<OLD.last_number
BEGIN SELECT RAISE(ABORT,'media identity'); END;
CREATE TRIGGER keep_media_asset BEFORE DELETE ON media_assets
WHEN OLD.session_id IS NULL OR EXISTS (SELECT 1 FROM sessions WHERE session_id=OLD.session_id)
BEGIN SELECT RAISE(ABORT,'preserve identity or delete owning session'); END;
CREATE TRIGGER check_media BEFORE INSERT ON media_revisions
WHEN EXISTS (SELECT 1 FROM media_revisions WHERE media_id=NEW.media_id AND revision=NEW.revision)
 OR (EXISTS (SELECT 1 FROM media_assets WHERE media_id=NEW.media_id AND session_id IS NOT NULL)
    AND (NEW.revision<>1 OR NEW.mime IS NULL OR NEW.mime NOT IN ('image/jpeg','image/png','image/webp')))
BEGIN SELECT RAISE(ABORT,'existing revision or invalid photo'); END;
CREATE TRIGGER count_media AFTER INSERT ON media_revisions
BEGIN UPDATE media_assets SET last_number=max(last_number,NEW.revision) WHERE media_id=NEW.media_id; END;
CREATE TRIGGER fixed_media BEFORE UPDATE ON media_revisions
BEGIN SELECT RAISE(ABORT,'immutable media revision'); END;

-- @ Foto | Kommentar, import | Journal, panel, eksport | V04 V06 | Ett privat bilde knyttet til akkurat én kommentar
CREATE TABLE note_media (
    session_id TEXT NOT NULL, -- Eier av kommentaren
    seq INTEGER NOT NULL, -- Sekvensen til noted, ikke et punktnummer
    position INTEGER NOT NULL CHECK (position>0), -- Stabil visningsrekkefølge i kommentaren
    title TEXT NOT NULL CHECK (length(trim(title))>0), -- Bildetekst ved lagring
    media_id TEXT NOT NULL UNIQUE, -- Privat engangs-ID i samme sesjon
    revision INTEGER NOT NULL CHECK (revision=1), -- Fast original, ingen senere redigering
    PRIMARY KEY (session_id,seq,position),
    UNIQUE (session_id,media_id),
    FOREIGN KEY (session_id,seq) REFERENCES point_notes ON DELETE CASCADE,
    FOREIGN KEY (media_id,revision) REFERENCES media_revisions ON DELETE NO ACTION
) STRICT;

CREATE TRIGGER seal_photo BEFORE INSERT ON note_media
WHEN EXISTS (SELECT 1 FROM events WHERE session_id=NEW.session_id AND seq=NEW.seq)
 OR NOT EXISTS (SELECT 1 FROM media_assets WHERE session_id=NEW.session_id AND media_id=NEW.media_id)
 OR EXISTS (SELECT 1 FROM note_media WHERE media_id=NEW.media_id)
BEGIN SELECT RAISE(ABORT,'sealed or wrong photo'); END;
CREATE TRIGGER fixed_photo BEFORE UPDATE ON note_media
BEGIN SELECT RAISE(ABORT,'immutable photo link'); END;
CREATE TRIGGER keep_photo BEFORE DELETE ON note_media
WHEN EXISTS (SELECT 1 FROM sessions WHERE session_id=OLD.session_id)
BEGIN SELECT RAISE(ABORT,'delete whole session only'); END;

-- @ Prosedyre | Bibliotek, import | Panel, rapport, eksport | V01 V02 J12 | Én binding til template i en bestemt plan
CREATE TABLE template_media (
    rev_key TEXT NOT NULL, -- Låst planrevisjon
    position INTEGER NOT NULL CHECK (position>0), -- Rekkefølge innen målet
    title TEXT NOT NULL CHECK (length(trim(title))>0), -- Visningsnavn slik det var ved publisering
    media_id TEXT NOT NULL, -- Delt prosedyremedium
    revision INTEGER NOT NULL CHECK (revision>0), -- Eksakt revisjon, aldri siste tilgjengelige
    PRIMARY KEY (rev_key,position),
    FOREIGN KEY (rev_key) REFERENCES template_revisions ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (media_id,revision) REFERENCES media_revisions ON DELETE RESTRICT
) STRICT;

CREATE TRIGGER seal_template_media BEFORE INSERT ON template_media
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=NEW.rev_key)
 OR NOT EXISTS (SELECT 1 FROM media_assets WHERE media_id=NEW.media_id AND session_id IS NULL)
BEGIN SELECT RAISE(ABORT,'sealed plan or private media'); END;
CREATE TRIGGER fixed_template_media BEFORE UPDATE ON template_media
BEGIN SELECT RAISE(ABORT,'immutable procedure'); END;
CREATE TRIGGER keep_template_media BEFORE DELETE ON template_media
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=OLD.rev_key)
BEGIN SELECT RAISE(ABORT,'delete revision only'); END;

-- @ Prosedyre | Bibliotek, import | Panel, rapport, eksport | V01 V02 J12 | Én binding til fase i en bestemt plan
CREATE TABLE phase_media (
    rev_key TEXT NOT NULL, -- Låst planrevisjon
    phase_id INTEGER NOT NULL, -- Lokal fase
    position INTEGER NOT NULL CHECK (position>0), -- Rekkefølge innen målet
    title TEXT NOT NULL CHECK (length(trim(title))>0), -- Visningsnavn slik det var ved publisering
    media_id TEXT NOT NULL, -- Delt prosedyremedium
    revision INTEGER NOT NULL CHECK (revision>0), -- Eksakt revisjon, aldri siste tilgjengelige
    PRIMARY KEY (rev_key,phase_id,position),
    FOREIGN KEY (rev_key,phase_id) REFERENCES phases ON DELETE CASCADE,
    FOREIGN KEY (media_id,revision) REFERENCES media_revisions ON DELETE RESTRICT
) STRICT;

CREATE TRIGGER seal_phase_media BEFORE INSERT ON phase_media
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=NEW.rev_key)
 OR NOT EXISTS (SELECT 1 FROM media_assets WHERE media_id=NEW.media_id AND session_id IS NULL)
BEGIN SELECT RAISE(ABORT,'sealed plan or private media'); END;
CREATE TRIGGER fixed_phase_media BEFORE UPDATE ON phase_media
BEGIN SELECT RAISE(ABORT,'immutable procedure'); END;
CREATE TRIGGER keep_phase_media BEFORE DELETE ON phase_media
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=OLD.rev_key)
BEGIN SELECT RAISE(ABORT,'delete revision only'); END;

-- @ Prosedyre | Bibliotek, import | Panel, rapport, eksport | V01 V02 J12 | Én binding til fasepunkt i en bestemt plan
CREATE TABLE phase_point_media (
    rev_key TEXT NOT NULL, -- Låst planrevisjon
    phase_id INTEGER NOT NULL, -- Lokal fase
    point_id INTEGER NOT NULL, -- Lokalt fasepunkt
    position INTEGER NOT NULL CHECK (position>0), -- Rekkefølge innen målet
    title TEXT NOT NULL CHECK (length(trim(title))>0), -- Visningsnavn slik det var ved publisering
    media_id TEXT NOT NULL, -- Delt prosedyremedium
    revision INTEGER NOT NULL CHECK (revision>0), -- Eksakt revisjon, aldri siste tilgjengelige
    PRIMARY KEY (rev_key,phase_id,point_id,position),
    FOREIGN KEY (rev_key,phase_id,point_id) REFERENCES phase_points ON DELETE CASCADE,
    FOREIGN KEY (media_id,revision) REFERENCES media_revisions ON DELETE RESTRICT
) STRICT;

CREATE TRIGGER seal_phase_point_media BEFORE INSERT ON phase_point_media
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=NEW.rev_key)
 OR NOT EXISTS (SELECT 1 FROM media_assets WHERE media_id=NEW.media_id AND session_id IS NULL)
BEGIN SELECT RAISE(ABORT,'sealed plan or private media'); END;
CREATE TRIGGER fixed_phase_point_media BEFORE UPDATE ON phase_point_media
BEGIN SELECT RAISE(ABORT,'immutable procedure'); END;
CREATE TRIGGER keep_phase_point_media BEFORE DELETE ON phase_point_media
WHEN EXISTS (SELECT 1 FROM template_revisions WHERE rev_key=OLD.rev_key)
BEGIN SELECT RAISE(ABORT,'delete revision only'); END;

COMMIT;
