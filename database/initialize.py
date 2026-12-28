import sqlite3
from pathlib import Path

from database.connection import get_connection, get_database_path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SCHEMA_VERSION = 1

EXPECTED_TABLE_COLUMNS = {
    "users": (
        "user_id",
        "employee_id",
        "full_name",
        "email",
        "role",
        "is_active",
        "created_at",
    ),
    "assets": (
        "asset_id",
        "asset_type",
        "serial_number",
        "assigned_user_id",
        "status",
        "created_at",
    ),
    "categories": (
        "category_id",
        "name",
        "description",
        "is_active",
        "created_at",
    ),
    "incidents": (
        "incident_id",
        "title",
        "description",
        "category_id",
        "priority",
        "status",
        "requester_id",
        "assigned_to_user_id",
        "asset_id",
        "created_at",
        "updated_at",
        "resolved_at",
        "closed_at",
        "pending_reason",
        "resolution_notes",
        "root_cause",
    ),
    "incident_history": (
        "history_id",
        "incident_id",
        "previous_status",
        "new_status",
        "previous_assignee_id",
        "new_assignee_id",
        "action",
        "reason",
        "changes_json",
        "changed_by_user_id",
        "changed_at",
    ),
    "incident_sla": (
        "incident_id",
        "response_target_minutes",
        "resolution_target_minutes",
        "first_response_at",
        "first_resolved_at",
    ),
}

EXPECTED_VIEW_COLUMNS = {
    "incident_sla_status": (
        "incident_id",
        "incident_status",
        "response_target_minutes",
        "resolution_target_minutes",
        "first_response_at",
        "first_resolved_at",
        "response_status",
        "resolution_status",
        "overall_status",
    )
}

REQUIRED_TRIGGERS = {
    "incidents_no_delete",
    "incidents_created_at_immutable",
    "incidents_validate_assignee_insert",
    "incidents_validate_assignee_update",
    "incident_history_validate_chronology",
    "incident_history_no_update",
    "incident_history_no_delete",
    "incident_sla_validate_insert",
    "incident_sla_validate_timestamps_insert",
    "incident_sla_protect_snapshot",
    "incident_sla_validate_timestamps_update",
    "incident_sla_no_delete",
}

REQUIRED_INDEXES = {
    "idx_incidents_status_priority_created",
    "idx_incidents_assignee_status",
    "idx_incidents_requester",
    "idx_incidents_category",
    "idx_incidents_asset",
    "idx_history_incident_changed",
    "idx_assets_assigned_user",
}


def _column_names(connection: sqlite3.Connection, table_or_view: str) -> tuple[str, ...]:
    rows = connection.execute(f'PRAGMA table_info("{table_or_view}")').fetchall()
    return tuple(row["name"] for row in rows)


def _apply_schema(connection: sqlite3.Connection, schema_sql: str) -> None:
    statement_buffer = ""

    for line in schema_sql.splitlines(keepends=True):
        statement_buffer += line

        if sqlite3.complete_statement(statement_buffer):
            statement = statement_buffer.strip()
            if statement:
                connection.execute(statement)
            statement_buffer = ""

    if statement_buffer.strip():
        raise RuntimeError("schema.sql contains an incomplete SQL statement")


def _verify_schema(connection: sqlite3.Connection) -> None:
    schema_version = connection.execute("PRAGMA user_version").fetchone()[0]
    if schema_version != SCHEMA_VERSION:
        raise RuntimeError(
            f"Incompatible database schema version: expected {SCHEMA_VERSION}, "
            f"found {schema_version}"
        )

    objects = connection.execute(
        """
        SELECT type, name
        FROM sqlite_master
        WHERE name NOT LIKE 'sqlite_%'
        """
    ).fetchall()
    tables = {row["name"] for row in objects if row["type"] == "table"}
    expected_tables = set(EXPECTED_TABLE_COLUMNS)

    if tables != expected_tables:
        missing = sorted(expected_tables - tables)
        unexpected = sorted(tables - expected_tables)
        raise RuntimeError(
            f"Incompatible database tables; missing={missing}, unexpected={unexpected}"
        )

    views = {row["name"] for row in objects if row["type"] == "view"}
    expected_views = set(EXPECTED_VIEW_COLUMNS)
    if views != expected_views:
        missing = sorted(expected_views - views)
        unexpected = sorted(views - expected_views)
        raise RuntimeError(
            f"Incompatible database views; missing={missing}, unexpected={unexpected}"
        )

    for table, expected_columns in EXPECTED_TABLE_COLUMNS.items():
        actual_columns = _column_names(connection, table)
        if actual_columns != expected_columns:
            raise RuntimeError(
                f"Incompatible columns in {table}: expected {expected_columns}, "
                f"found {actual_columns}"
            )

    for table_row in connection.execute("PRAGMA table_list"):
        if (
            table_row["name"] in expected_tables
            and table_row["type"] == "table"
            and table_row["strict"] != 1
        ):
            raise RuntimeError(f"Database table {table_row['name']} is not STRICT")

    for view, expected_columns in EXPECTED_VIEW_COLUMNS.items():
        actual_columns = _column_names(connection, view)
        if actual_columns != expected_columns:
            raise RuntimeError(
                f"Incompatible columns in view {view}: expected {expected_columns}, "
                f"found {actual_columns}"
            )

    trigger_names = {
        row["name"]
        for row in objects
        if row["type"] == "trigger"
    }
    missing_triggers = sorted(REQUIRED_TRIGGERS - trigger_names)
    if missing_triggers:
        raise RuntimeError(f"Database is missing required triggers: {missing_triggers}")

    index_names = {
        row["name"]
        for row in objects
        if row["type"] == "index"
    }
    missing_indexes = sorted(REQUIRED_INDEXES - index_names)
    if missing_indexes:
        raise RuntimeError(f"Database is missing required indexes: {missing_indexes}")

    if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
        raise RuntimeError("SQLite foreign-key enforcement is disabled")

    violations = connection.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise RuntimeError(f"Database contains foreign-key violations: {violations}")


def initialize_database() -> Path:
    """Create the database schema if the database file is new, then verify it."""
    database_path = get_database_path()
    database_existed = database_path.exists()
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")
        existing_objects = connection.execute(
            "SELECT name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
        ).fetchall()

        if not existing_objects:
            schema_version = connection.execute("PRAGMA user_version").fetchone()[0]
            if database_existed and schema_version != SCHEMA_VERSION:
                raise RuntimeError(
                    "Database file exists but has no application schema and no "
                    f"recoverable initialization marker: {database_path}"
                )
            if not database_existed:
                connection.rollback()
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                connection.execute("BEGIN IMMEDIATE")

                existing_objects = connection.execute(
                    "SELECT name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
                ).fetchall()
                if existing_objects:
                    _verify_schema(connection)
                    connection.commit()
                    return database_path

                schema_version = connection.execute("PRAGMA user_version").fetchone()[0]
                if schema_version != SCHEMA_VERSION:
                    raise RuntimeError(
                        "Database initialization marker changed while acquiring "
                        "the schema lock"
                    )

            _apply_schema(connection, schema_sql)
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

        _verify_schema(connection)
        connection.commit()
        return database_path
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        raise
    finally:
        connection.close()
