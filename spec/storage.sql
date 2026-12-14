-- AP2 design fixture only. Never apply to an existing user database.
PRAGMA foreign_keys = ON;
BEGIN IMMEDIATE;
PRAGMA user_version = 1;

-- Alle revisjoner. Høyeste nummer per ID er gjeldende; full tilbakeføring oppretter en ny rad.
CREATE TABLE template_versions (
    template_id TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    saved_ms INTEGER NOT NULL CHECK (saved_ms >= 0),
    plan TEXT NOT NULL CHECK (json_valid(plan)),
    PRIMARY KEY (template_id, revision)
) STRICT;

CREATE TRIGGER no_template_edit BEFORE UPDATE ON template_versions
BEGIN SELECT RAISE(ABORT, 'immutable template revision'); END;

-- Sesjonsoversikt. Status og revisjon er avledet fra journalen, uten binding til nåværende bibliotek.
CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('running','waiting_event','waiting_confirmation','paused',
                                            'completed','ended','unfinished')),
    revision INTEGER NOT NULL CHECK (revision > 0)
) STRICT;

CREATE UNIQUE INDEX one_active_session ON sessions ((1))
    WHERE status IN ('running','waiting_event','waiting_confirmation','paused');

CREATE TRIGGER keep_active BEFORE DELETE ON sessions
WHEN OLD.status NOT IN ('completed','ended','unfinished')
BEGIN SELECT RAISE(ABORT, 'active session'); END;

-- Én komplett Hendelse per rad. Indekser bruker data fra dokumentet, ikke en alternativ journal.
CREATE TABLE events (
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    seq INTEGER NOT NULL CHECK (seq > 0),
    event TEXT NOT NULL CHECK (json_valid(event)),
    PRIMARY KEY (session_id, seq),
    CHECK (json_extract(event,'$.session_id') IS session_id AND json_extract(event,'$.seq') IS seq),
    CHECK (json_type(event,'$.kind') IS 'text' AND (seq = 1) = (json_extract(event,'$.kind') = 'started')),
    CHECK (json_extract(event,'$.kind') <> 'state_restored'
           OR json_type(event,'$.payload.restored.boot_id') IS 'text')
) STRICT;

CREATE UNIQUE INDEX once_per_boot ON events (session_id, json_extract(event,'$.payload.restored.boot_id'))
    WHERE json_extract(event,'$.kind') = 'state_restored';
CREATE UNIQUE INDEX one_point_result ON events (session_id, json_extract(event,'$.phase_id'),
    json_extract(event,'$.attempt'), json_extract(event,'$.point_id'))
    WHERE json_extract(event,'$.kind') IN ('reached','confirmed','skipped');

CREATE TRIGGER ordered_event BEFORE INSERT ON events
WHEN NEW.seq <> (SELECT coalesce(max(seq),0) + 1 FROM events WHERE session_id = NEW.session_id)
 OR EXISTS (SELECT 1 FROM events WHERE session_id = NEW.session_id AND seq = NEW.seq - 1
            AND json_extract(event,'$.kind') IN ('finished','aborted','interrupted'))
BEGIN SELECT RAISE(ABORT, 'invalid continuation'); END;

CREATE TRIGGER no_event_edit BEFORE UPDATE ON events
BEGIN SELECT RAISE(ABORT, 'immutable event'); END;

CREATE TRIGGER no_partial_delete BEFORE DELETE ON events
WHEN EXISTS (SELECT 1 FROM sessions WHERE session_id = OLD.session_id)
BEGIN SELECT RAISE(ABORT, 'delete whole session only'); END;

-- HTML som UTF-8-byte og kontrollsum. En rapport kan ikke vise til en ukjent journalgrense.
CREATE TABLE reports (
    report_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    through_seq INTEGER NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('ordinary','historical')),
    generated_ms INTEGER NOT NULL CHECK (generated_ms >= 0),
    filename TEXT NOT NULL,
    digest TEXT NOT NULL CHECK (length(digest) = 64 AND digest NOT GLOB '*[^0-9a-f]*'),
    html BLOB NOT NULL CHECK (length(html) > 0),
    UNIQUE (session_id, through_seq, report_id),
    FOREIGN KEY (session_id, through_seq) REFERENCES events(session_id, seq) ON DELETE CASCADE
) STRICT;

-- Automatisk bestilling ved slutt. Markér bevisst slettet før rapporten fjernes. Ingen rad for ren import.
CREATE TABLE final_jobs (
    session_id TEXT PRIMARY KEY,
    through_seq INTEGER NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('pending','ready','failed','removed')),
    report_id TEXT,
    error TEXT CHECK (error IS NULL OR json_valid(error)),
    CHECK ((state = 'ready') = (report_id IS NOT NULL)),
    CHECK ((state = 'failed') = (error IS NOT NULL)),
    FOREIGN KEY (session_id, through_seq) REFERENCES events(session_id, seq) ON DELETE CASCADE,
    FOREIGN KEY (session_id, through_seq, report_id)
        REFERENCES reports(session_id, through_seq, report_id) DEFERRABLE INITIALLY DEFERRED
) STRICT;

-- Svar med nøkkel, operatørbinding og innholdshash. Ingen kopi av brukerens notater eller filer.
CREATE TABLE receipts (
    request_id TEXT PRIMARY KEY,
    actor_key TEXT NOT NULL,
    request_hash TEXT NOT NULL CHECK (length(request_hash) = 64),
    result TEXT NOT NULL CHECK (json_valid(result) AND json_extract(result,'$.request_id') IS request_id)
) STRICT;

-- Meldinger og resultat av vedlikehold. Ikke bruk dette som alternativ kilde til prosesshistorikk.
CREATE TABLE messages (
    message_id TEXT PRIMARY KEY,
    at_ms INTEGER NOT NULL CHECK (at_ms >= 0),
    level TEXT NOT NULL CHECK (level IN ('info','warning','error')),
    source TEXT NOT NULL,
    message TEXT NOT NULL,
    resolved_ms INTEGER CHECK (resolved_ms IS NULL OR resolved_ms >= 0)
) STRICT;

-- Høyst én rad. Manglende rad betyr dokumenterte standardvalg og ingen registrert kopi.
CREATE TABLE preferences (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    default_keep INTEGER NOT NULL DEFAULT 100 CHECK (default_keep > 0),
    last_backup TEXT CHECK (last_backup IS NULL OR json_valid(last_backup))
) STRICT;

COMMIT;
