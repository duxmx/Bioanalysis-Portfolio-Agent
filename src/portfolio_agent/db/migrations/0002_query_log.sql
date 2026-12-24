-- Migration 0002: every question put to the assistant (ADR-0004, ADR-0011).
CREATE TABLE query_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    -- Follow-up questions share a session. NULL when none was started.
    session_id TEXT,
    asked_at   TEXT    NOT NULL,
    question   TEXT    NOT NULL CHECK (question <> ''),
    model      TEXT    NOT NULL CHECK (model <> ''),
    -- A list of {tool, arguments, status, result}, in the order called.
    tool_calls TEXT    NOT NULL CHECK (json_valid(tool_calls)),
    answer     TEXT    NOT NULL,
    -- 'success', or the reason there is no complete answer.
    ended      TEXT    NOT NULL CHECK (ended <> ''),
    turns      INTEGER NOT NULL CHECK (turns >= 0),
    -- The SDK's estimate. NULL when it gave none.
    cost_usd   REAL
);

CREATE TRIGGER query_log_no_update BEFORE UPDATE ON query_log
BEGIN
    SELECT RAISE(ABORT, 'query_log is append-only');
END;

CREATE TRIGGER query_log_no_delete BEFORE DELETE ON query_log
BEGIN
    SELECT RAISE(ABORT, 'query_log is append-only');
END;

-- As for audit_log: INSERT OR REPLACE does not fire the delete trigger.
CREATE TRIGGER query_log_no_replace BEFORE INSERT ON query_log
WHEN EXISTS (SELECT 1 FROM query_log WHERE id = NEW.id)
BEGIN
    SELECT RAISE(ABORT, 'query_log is append-only');
END;
