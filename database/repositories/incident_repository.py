
import sqlite3
from collections.abc import Mapping
from typing import Any

from database.connection import transaction


INCIDENT_SELECT = """
    SELECT
        i.*,
        c.name AS category_name,
        requester.full_name AS requester_name,
        assignee.full_name AS assigned_to_name,
        a.asset_type,
        a.serial_number
    FROM incidents i
    JOIN categories c ON c.category_id = i.category_id
    JOIN users requester ON requester.user_id = i.requester_id
    LEFT JOIN users assignee ON assignee.user_id = i.assigned_to_user_id
    LEFT JOIN assets a ON a.asset_id = i.asset_id
"""

INCIDENT_CREATE_FIELDS = {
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
}

INCIDENT_UPDATE_FIELDS = {
    "title",
    "description",
    "category_id",
    "priority",
    "status",
    "requester_id",
    "assigned_to_user_id",
    "asset_id",
    "updated_at",
    "resolved_at",
    "closed_at",
    "pending_reason",
    "resolution_notes",
    "root_cause",
}


def get_incident(incident_id: str) -> dict[str, Any] | None:
    """Retrieve one incident by its reference."""
    with transaction(immediate=False) as connection:
        row = connection.execute(
            INCIDENT_SELECT + " WHERE i.incident_id = ?",
            (incident_id,),
        ).fetchone()

        return dict(row) if row else None


def list_incidents(
    *,
    status: str | None = None,
    priority: str | None = None,
    category_id: int | None = None,
    assigned_to_user_id: int | None = None,
    requester_id: int | None = None,
    asset_id: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """List incidents with optional filters and pagination."""

    if not 1 <= limit <= 500:
        raise ValueError("Limit must be between 1 and 500")

    if offset < 0:
        raise ValueError("Offset cannot be negative")

    filters = {
        "i.status": status,
        "i.priority": priority,
        "i.category_id": category_id,
        "i.assigned_to_user_id": assigned_to_user_id,
        "i.requester_id": requester_id,
        "i.asset_id": asset_id,
    }

    conditions = []
    parameters = []

    for column, value in filters.items():
        if value is not None:
            conditions.append(f"{column} = ?")
            parameters.append(value)

    query = INCIDENT_SELECT

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += """
        ORDER BY
            i.created_at DESC,
            i.incident_id DESC
        LIMIT ? OFFSET ?
    """

    parameters.extend([limit, offset])

    with transaction(immediate=False) as connection:
        rows = connection.execute(query, parameters).fetchall()

        return [dict(row) for row in rows]


def get_incident_history(
    incident_id: str,
) -> list[dict[str, Any]]:
    """Retrieve the audit history of an incident."""
    with transaction(immediate=False) as connection:
        rows = connection.execute(
            """
            SELECT
                h.*,
                actor.full_name AS changed_by_name,
                previous_assignee.full_name AS previous_assignee_name,
                new_assignee.full_name AS new_assignee_name
            FROM incident_history h
            JOIN users actor
                ON actor.user_id = h.changed_by_user_id
            LEFT JOIN users previous_assignee
                ON previous_assignee.user_id = h.previous_assignee_id
            LEFT JOIN users new_assignee
                ON new_assignee.user_id = h.new_assignee_id
            WHERE h.incident_id = ?
            ORDER BY h.changed_at ASC, h.history_id ASC
            """,
            (incident_id,),
        ).fetchall()

        return [dict(row) for row in rows]


def get_incident_sla(
    incident_id: str,
) -> dict[str, Any] | None:
    """Retrieve the calculated SLA status of an incident."""
    with transaction(immediate=False) as connection:
        row = connection.execute(
            """
            SELECT *
            FROM incident_sla_status
            WHERE incident_id = ?
            """,
            (incident_id,),
        ).fetchone()

        return dict(row) if row else None


def create_incident_record(
    connection: sqlite3.Connection,
    incident_data: Mapping[str, Any],
) -> str:
    """Insert an incident using a caller-owned connection."""
    required_fields = {
        "incident_id",
        "title",
        "description",
        "category_id",
        "priority",
        "requester_id",
        "created_at",
        "updated_at",
    }
    supplied_fields = set(incident_data)
    missing = required_fields - supplied_fields
    unexpected = supplied_fields - INCIDENT_CREATE_FIELDS

    if missing:
        raise ValueError(f"Missing incident fields: {sorted(missing)}")

    if unexpected:
        raise ValueError(f"Unsupported incident fields: {sorted(unexpected)}")

    fields = list(incident_data)
    columns = ", ".join(fields)
    placeholders = ", ".join("?" for _ in fields)

    connection.execute(
        f"""
        INSERT INTO incidents ({columns})
        VALUES ({placeholders})
        """,
        [incident_data[field] for field in fields],
    )

    return incident_data["incident_id"]


def create_incident_sla(
    connection: sqlite3.Connection,
    incident_id: str,
    response_target_minutes: int,
    resolution_target_minutes: int,
) -> None:
    """Insert the SLA snapshot for an incident."""
    connection.execute(
        """
        INSERT INTO incident_sla (
            incident_id,
            response_target_minutes,
            resolution_target_minutes
        )
        VALUES (?, ?, ?)
        """,
        (
            incident_id,
            response_target_minutes,
            resolution_target_minutes,
        ),
    )


def create_incident_history(
    connection: sqlite3.Connection,
    *,
    incident_id: str,
    new_status: str,
    action: str,
    changed_by_user_id: int,
    changed_at: str,
    previous_status: str | None = None,
    previous_assignee_id: int | None = None,
    new_assignee_id: int | None = None,
    reason: str | None = None,
    changes_json: str = "{}",
) -> int:
    """Insert an incident audit-history record."""
    cursor = connection.execute(
        """
        INSERT INTO incident_history (
            incident_id,
            previous_status,
            new_status,
            previous_assignee_id,
            new_assignee_id,
            action,
            reason,
            changes_json,
            changed_by_user_id,
            changed_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            incident_id,
            previous_status,
            new_status,
            previous_assignee_id,
            new_assignee_id,
            action,
            reason,
            changes_json,
            changed_by_user_id,
            changed_at,
        ),
    )

    if cursor.lastrowid is None:
        raise RuntimeError("SQLite did not return the incident history record ID")

    return cursor.lastrowid


def update_incident_record(
    connection: sqlite3.Connection,
    incident_id: str,
    updates: Mapping[str, Any],
) -> bool:
    """Update approved incident fields using a caller-owned connection."""
    if not updates:
        raise ValueError("At least one incident field must be provided")

    unexpected = set(updates) - INCIDENT_UPDATE_FIELDS
    if unexpected:
        raise ValueError(f"Unsupported incident fields: {sorted(unexpected)}")

    fields = list(updates)
    assignments = ", ".join(f"{field} = ?" for field in fields)

    cursor = connection.execute(
        f"""
        UPDATE incidents
        SET {assignments}
        WHERE incident_id = ?
        """,
        [updates[field] for field in fields] + [incident_id],
    )

    return cursor.rowcount > 0