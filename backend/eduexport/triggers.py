"""Database triggers that fill eduexport_exportchange (G2 change tracking).

PostgreSQL triggers are installed by migration 0002 and replaced by 0003, which also
records the writing transaction's id (`txid`, contract v1.4.0). SQLite (local tests)
rebuilds a table on many schema changes and drops its triggers, so on SQLite they are
(re)created idempotently after every migrate; SQLite has no transaction ids and keeps
txid = 0 (one writer at a time, so id order is commit order there).
"""

TABLE = 'eduexport_exportchange'

# Migration 0002 (contract v1.2.0); kept for reversing 0003.
POSTGRES_INSTALL_V1 = f"""
CREATE OR REPLACE FUNCTION eduexport_log_attempt() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        INSERT INTO {TABLE} (entity, op, record_id, attempt_id, question_id, changed_at)
        VALUES ('attempt', 'D', OLD.id, OLD.id, NULL, now());
        RETURN OLD;
    END IF;
    IF NEW.is_completed OR (TG_OP = 'UPDATE' AND OLD.is_completed) THEN
        INSERT INTO {TABLE} (entity, op, record_id, attempt_id, question_id, changed_at)
        VALUES ('attempt', left(TG_OP, 1), NEW.id, NEW.id, NULL, now());
    END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION eduexport_log_answer() RETURNS trigger AS $$
DECLARE row_attempt bigint;
BEGIN
    IF TG_OP = 'DELETE' THEN
        row_attempt := OLD.attempt_id;
    ELSE
        row_attempt := NEW.attempt_id;
    END IF;
    IF EXISTS (SELECT 1 FROM tests_app_attempt WHERE id = row_attempt AND is_completed) THEN
        IF TG_OP = 'DELETE' THEN
            INSERT INTO {TABLE} (entity, op, record_id, attempt_id, question_id, changed_at)
            VALUES ('answer', 'D', OLD.id, OLD.attempt_id, OLD.question_id, now());
        ELSE
            INSERT INTO {TABLE} (entity, op, record_id, attempt_id, question_id, changed_at)
            VALUES ('answer', left(TG_OP, 1), NEW.id, NEW.attempt_id, NEW.question_id, now());
        END IF;
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS eduexport_attempt_change ON tests_app_attempt;
CREATE TRIGGER eduexport_attempt_change AFTER INSERT OR UPDATE OR DELETE ON tests_app_attempt
    FOR EACH ROW EXECUTE FUNCTION eduexport_log_attempt();
DROP TRIGGER IF EXISTS eduexport_answer_change ON tests_app_attemptanswer;
CREATE TRIGGER eduexport_answer_change AFTER INSERT OR UPDATE OR DELETE ON tests_app_attemptanswer
    FOR EACH ROW EXECUTE FUNCTION eduexport_log_answer();
"""

# v1.4.0: every change row carries the id of the transaction that wrote it. The feed
# only hands out rows of transactions that have finished (see export._horizon), so a
# transaction that commits late can never be skipped.
POSTGRES_INSTALL = f"""
CREATE OR REPLACE FUNCTION eduexport_log_attempt() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        INSERT INTO {TABLE} (entity, op, record_id, attempt_id, question_id, changed_at, txid)
        VALUES ('attempt', 'D', OLD.id, OLD.id, NULL, now(), pg_current_xact_id()::text::bigint);
        RETURN OLD;
    END IF;
    IF NEW.is_completed OR (TG_OP = 'UPDATE' AND OLD.is_completed) THEN
        INSERT INTO {TABLE} (entity, op, record_id, attempt_id, question_id, changed_at, txid)
        VALUES ('attempt', left(TG_OP, 1), NEW.id, NEW.id, NULL, now(), pg_current_xact_id()::text::bigint);
    END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION eduexport_log_answer() RETURNS trigger AS $$
DECLARE row_attempt bigint;
BEGIN
    IF TG_OP = 'DELETE' THEN
        row_attempt := OLD.attempt_id;
    ELSE
        row_attempt := NEW.attempt_id;
    END IF;
    IF EXISTS (SELECT 1 FROM tests_app_attempt WHERE id = row_attempt AND is_completed) THEN
        IF TG_OP = 'DELETE' THEN
            INSERT INTO {TABLE} (entity, op, record_id, attempt_id, question_id, changed_at, txid)
            VALUES ('answer', 'D', OLD.id, OLD.attempt_id, OLD.question_id, now(), pg_current_xact_id()::text::bigint);
        ELSE
            INSERT INTO {TABLE} (entity, op, record_id, attempt_id, question_id, changed_at, txid)
            VALUES ('answer', left(TG_OP, 1), NEW.id, NEW.attempt_id, NEW.question_id, now(), pg_current_xact_id()::text::bigint);
        END IF;
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS eduexport_attempt_change ON tests_app_attempt;
CREATE TRIGGER eduexport_attempt_change AFTER INSERT OR UPDATE OR DELETE ON tests_app_attempt
    FOR EACH ROW EXECUTE FUNCTION eduexport_log_attempt();
DROP TRIGGER IF EXISTS eduexport_answer_change ON tests_app_attemptanswer;
CREATE TRIGGER eduexport_answer_change AFTER INSERT OR UPDATE OR DELETE ON tests_app_attemptanswer
    FOR EACH ROW EXECUTE FUNCTION eduexport_log_answer();
"""

POSTGRES_REMOVE = """
DROP TRIGGER IF EXISTS eduexport_attempt_change ON tests_app_attempt;
DROP TRIGGER IF EXISTS eduexport_answer_change ON tests_app_attemptanswer;
DROP FUNCTION IF EXISTS eduexport_log_attempt();
DROP FUNCTION IF EXISTS eduexport_log_answer();
"""

_COLS = '(entity, op, record_id, attempt_id, question_id, changed_at)'
_COMPLETED = "(SELECT is_completed FROM tests_app_attempt WHERE id = {}.attempt_id)"

SQLITE_INSTALL = [
    f"""CREATE TRIGGER IF NOT EXISTS eduexport_attempt_ins AFTER INSERT ON tests_app_attempt
        WHEN NEW.is_completed BEGIN
        INSERT INTO {TABLE} {_COLS} VALUES ('attempt', 'I', NEW.id, NEW.id, NULL, CURRENT_TIMESTAMP);
        END""",
    f"""CREATE TRIGGER IF NOT EXISTS eduexport_attempt_upd AFTER UPDATE ON tests_app_attempt
        WHEN NEW.is_completed OR OLD.is_completed BEGIN
        INSERT INTO {TABLE} {_COLS} VALUES ('attempt', 'U', NEW.id, NEW.id, NULL, CURRENT_TIMESTAMP);
        END""",
    f"""CREATE TRIGGER IF NOT EXISTS eduexport_attempt_del AFTER DELETE ON tests_app_attempt BEGIN
        INSERT INTO {TABLE} {_COLS} VALUES ('attempt', 'D', OLD.id, OLD.id, NULL, CURRENT_TIMESTAMP);
        END""",
    f"""CREATE TRIGGER IF NOT EXISTS eduexport_answer_ins AFTER INSERT ON tests_app_attemptanswer
        WHEN {_COMPLETED.format('NEW')} BEGIN
        INSERT INTO {TABLE} {_COLS}
        VALUES ('answer', 'I', NEW.id, NEW.attempt_id, NEW.question_id, CURRENT_TIMESTAMP);
        END""",
    f"""CREATE TRIGGER IF NOT EXISTS eduexport_answer_upd AFTER UPDATE ON tests_app_attemptanswer
        WHEN {_COMPLETED.format('NEW')} BEGIN
        INSERT INTO {TABLE} {_COLS}
        VALUES ('answer', 'U', NEW.id, NEW.attempt_id, NEW.question_id, CURRENT_TIMESTAMP);
        END""",
    f"""CREATE TRIGGER IF NOT EXISTS eduexport_answer_del AFTER DELETE ON tests_app_attemptanswer
        WHEN {_COMPLETED.format('OLD')} BEGIN
        INSERT INTO {TABLE} {_COLS}
        VALUES ('answer', 'D', OLD.id, OLD.attempt_id, OLD.question_id, CURRENT_TIMESTAMP);
        END""",
]


def install_postgres_v1(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute(POSTGRES_INSTALL_V1)


def install_postgres(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute(POSTGRES_INSTALL)


def remove_postgres(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute(POSTGRES_REMOVE)


def ensure_sqlite_triggers(using='default', **kwargs):
    from django.db import connections

    connection = connections[using]
    if connection.vendor != 'sqlite':
        return
    tables = set(connection.introspection.table_names())
    if not {TABLE, 'tests_app_attempt', 'tests_app_attemptanswer'} <= tables:
        return
    with connection.cursor() as cursor:
        for statement in SQLITE_INSTALL:
            cursor.execute(statement)
