-- Migration 0001: the standardized store. Later milestones add theirs as new
-- numbered migrations; this file never changes once merged.
--
-- The audit_log table and its triggers are adapted from Countersign's
-- src/countersign/db/migrations/0001_initial.sql.

-- One read of one source system.
CREATE TABLE snapshots (
    snapshot_id  INTEGER PRIMARY KEY,
    kind         TEXT    NOT NULL CHECK (kind IN ('portfolio', 'samples')),
    source       TEXT    NOT NULL CHECK (source <> ''),
    -- When it was loaded, and the date the data describes.
    taken_at     TEXT    NOT NULL,
    as_of        TEXT    NOT NULL CHECK (as_of IS date(as_of)),
    record_count INTEGER NOT NULL CHECK (record_count >= 0)
);

-- ADR-0006: every record as it arrived, including those that did not parse.
CREATE TABLE source_records (
    record_id   INTEGER PRIMARY KEY,
    snapshot_id INTEGER NOT NULL REFERENCES snapshots (snapshot_id),
    kind        TEXT    NOT NULL CHECK (kind IN ('project', 'task', 'sample', 'rejected')),
    source_id   TEXT    NOT NULL,
    raw         TEXT    NOT NULL CHECK (json_valid(raw))
);
CREATE INDEX ix_source_records_source ON source_records (snapshot_id, source_id);

CREATE TABLE cros (
    cro_id         TEXT PRIMARY KEY,
    canonical_name TEXT NOT NULL UNIQUE
);

CREATE TABLE cro_aliases (
    alias  TEXT PRIMARY KEY,
    cro_id TEXT NOT NULL REFERENCES cros (cro_id)
);
CREATE INDEX ix_cro_aliases_cro ON cro_aliases (cro_id);

-- A NULL in a standardized column means the source value was missing or could
-- not be mapped, and quality_issues says which.
CREATE TABLE studies (
    snapshot_id      INTEGER NOT NULL REFERENCES snapshots (snapshot_id),
    study_id         TEXT    NOT NULL,
    record_id        INTEGER NOT NULL REFERENCES source_records (record_id),
    source_id        TEXT    NOT NULL,
    program_id       TEXT,
    phase            TEXT,
    assay_type       TEXT,
    therapeutic_area TEXT,
    cro_id           TEXT    REFERENCES cros (cro_id),
    status           TEXT
                     CHECK (status IN ('planning', 'active', 'on_hold', 'complete', 'stopped')),
    planned_start    TEXT    CHECK (planned_start IS date(planned_start)),
    planned_end      TEXT    CHECK (planned_end IS date(planned_end)),
    actual_end       TEXT    CHECK (actual_end IS date(actual_end)),
    percent_complete REAL    NOT NULL,
    -- Text people typed into the source. Data, never instructions (ADR-0003).
    untrusted_name   TEXT    NOT NULL,
    PRIMARY KEY (snapshot_id, study_id)
);
CREATE INDEX ix_studies_cro ON studies (snapshot_id, cro_id);

CREATE TABLE milestones (
    snapshot_id      INTEGER NOT NULL,
    milestone_id     TEXT    NOT NULL,
    record_id        INTEGER NOT NULL REFERENCES source_records (record_id),
    study_id         TEXT    NOT NULL,
    kind             TEXT,
    status           TEXT    CHECK (status IN ('not_started', 'in_progress', 'complete')),
    planned_start    TEXT    CHECK (planned_start IS date(planned_start)),
    planned_end      TEXT    CHECK (planned_end IS date(planned_end)),
    actual_end       TEXT    CHECK (actual_end IS date(actual_end)),
    percent_complete REAL    NOT NULL,
    untrusted_note   TEXT    NOT NULL,
    PRIMARY KEY (snapshot_id, milestone_id),
    FOREIGN KEY (snapshot_id, study_id) REFERENCES studies (snapshot_id, study_id)
);
CREATE INDEX ix_milestones_study ON milestones (snapshot_id, study_id);

-- study_id has no foreign key: it matches a study in the portfolio snapshot
-- loaded alongside this one, which has a different snapshot_id.
CREATE TABLE sample_counts (
    snapshot_id    INTEGER NOT NULL REFERENCES snapshots (snapshot_id),
    study_id       TEXT    NOT NULL,
    record_id      INTEGER NOT NULL REFERENCES source_records (record_id),
    source_id      TEXT    NOT NULL,
    expected       INTEGER NOT NULL,
    received       INTEGER NOT NULL,
    analyzed       INTEGER NOT NULL,
    last_shipment  TEXT    CHECK (last_shipment IS date(last_shipment)),
    tracking_state TEXT    NOT NULL,
    PRIMARY KEY (snapshot_id, study_id)
);

-- ADR-0005: everything standardization could not map or found contradictory.
CREATE TABLE quality_issues (
    issue_id    INTEGER PRIMARY KEY,
    snapshot_id INTEGER NOT NULL REFERENCES snapshots (snapshot_id),
    -- NULL only when the problem is a record that does not exist.
    record_id   INTEGER REFERENCES source_records (record_id),
    source_id   TEXT    NOT NULL,
    study_id    TEXT,
    field       TEXT    NOT NULL,
    problem     TEXT    NOT NULL CHECK (problem <> ''),
    raw_value   TEXT,
    detail      TEXT    NOT NULL
);
CREATE INDEX ix_quality_issues_snapshot ON quality_issues (snapshot_id, problem);
CREATE INDEX ix_quality_issues_study ON quality_issues (snapshot_id, study_id);

CREATE TABLE audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    occurred_at TEXT    NOT NULL,
    actor       TEXT    NOT NULL CHECK (actor <> ''),
    action      TEXT    NOT NULL CHECK (action <> ''),
    entity_type TEXT    NOT NULL,
    entity_id   INTEGER NOT NULL,
    detail      TEXT    NOT NULL DEFAULT '{}' CHECK (json_valid(detail))
);
CREATE INDEX ix_audit_entity ON audit_log (entity_type, entity_id, id);

-- ADR-0004: append-only, enforced by the database rather than by convention.
CREATE TRIGGER audit_log_no_update BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;

CREATE TRIGGER audit_log_no_delete BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;

-- INSERT OR REPLACE removes the old row without firing the delete trigger,
-- unless recursive_triggers is on, and that is a setting of the connection.
CREATE TRIGGER audit_log_no_replace BEFORE INSERT ON audit_log
WHEN EXISTS (SELECT 1 FROM audit_log WHERE id = NEW.id)
BEGIN
    SELECT RAISE(ABORT, 'audit_log is append-only');
END;

-- The newest snapshot of each source. The query layer reads these.
CREATE VIEW current_snapshots AS
    SELECT * FROM snapshots
    WHERE snapshot_id IN (SELECT max(snapshot_id) FROM snapshots GROUP BY kind);

CREATE VIEW current_studies AS
    SELECT * FROM studies WHERE snapshot_id IN (SELECT snapshot_id FROM current_snapshots);

CREATE VIEW current_milestones AS
    SELECT * FROM milestones WHERE snapshot_id IN (SELECT snapshot_id FROM current_snapshots);

CREATE VIEW current_sample_counts AS
    SELECT * FROM sample_counts WHERE snapshot_id IN (SELECT snapshot_id FROM current_snapshots);

CREATE VIEW current_quality_issues AS
    SELECT * FROM quality_issues WHERE snapshot_id IN (SELECT snapshot_id FROM current_snapshots);
