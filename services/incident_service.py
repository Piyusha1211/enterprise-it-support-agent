import json
import re
import sqlite3
from datetime import datetime, timezone
from typing import Any

from database.connection import transaction
from database.repositories import incident_repository as repository

SLA_TARGETS = {
    "Critical": (15, 240),
    "High": (60, 480),
    "Medium": (240, 1440),
    "Low": (480, 4320),
}

ALLOWED_TRANSITIONS = {
    "New": {"Assigned"},
    "Assigned": {"In Progress"},
    "In Progress": {"Pending", "Resolved"},
    "Pending": {"In Progress", "Resolved"},
    "Resolved": {"In Progress", "Closed"},
    "Closed": set(),
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def _get_incident(
    connection: sqlite3.Connection,
    incident_id: str,
) -> dict[str, Any] | None:
    """Read an incident using the caller's existing connection."""
    row = connection.execute(
        repository.INCIDENT_SELECT + " WHERE i.incident_id = ?",
        (incident_id,),
    ).fetchone()

    return dict(row) if row else None


def _require_actor(
    connection: sqlite3.Connection,
    user_id: int,
) -> dict[str, Any]:
    row = connection.execute(
        """
        SELECT user_id, full_name, role, is_active
        FROM users
        WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()

    if row is None or not row["is_active"]:
        raise ValueError("Actor must be an active user.")

    if row["role"] not in ("support_analyst", "admin"):
        raise ValueError("Only support analysts or admins can perform this action.")

    return dict(row)


def _require_active_assignee(
    connection: sqlite3.Connection,
    assignee_id: int | None,
) -> None:
    if assignee_id is None:
        raise ValueError("Incident must be assigned before work can proceed.")

    row = connection.execute(
        """
        SELECT is_active
        FROM users
        WHERE user_id = ?
          AND role IN ('support_analyst', 'admin')
        """,
        (assignee_id,),
    ).fetchone()

    if row is None or not row["is_active"]:
        raise ValueError(
            "The assigned analyst is inactive or invalid. "
            "Reassign the incident before proceeding."
        )


def _next_incident_id(connection: sqlite3.Connection) -> str:
    rows = connection.execute(
        "SELECT incident_id FROM incidents"
    ).fetchall()

    numbers = [
        int(match.group(1))
        for row in rows
        if (match := re.fullmatch(r"INC-(\d+)", row["incident_id"]))
    ]

    return f"INC-{max(numbers, default=1000) + 1}"


def _record_history(
    connection: sqlite3.Connection,
    *,
    incident_id: str,
    status: str,
    action: str,
    actor_id: int,
    timestamp: str,
    previous_status: str | None = None,
    previous_assignee_id: int | None = None,
    new_assignee_id: int | None = None,
    reason: str | None = None,
    changes: dict[str, Any] | None = None,
) -> None:
    repository.create_incident_history(
        connection,
        incident_id=incident_id,
        previous_status=previous_status,
        new_status=status,
        previous_assignee_id=previous_assignee_id,
        new_assignee_id=new_assignee_id,
        action=action,
        reason=reason,
        changes_json=json.dumps(changes or {}, sort_keys=True),
        changed_by_user_id=actor_id,
        changed_at=timestamp,
    )


def create_incident(
    *,
    title: str,
    description: str,
    category_id: int,
    priority: str,
    requester_id: int,
    assigned_to_user_id: int | None = None,
    asset_id: str | None = None,
    actor_user_id: int | None = None,
) -> str:
    """Create an incident, SLA snapshot and audit record atomically."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Title is required.")

    if not isinstance(description, str) or not description.strip():
        raise ValueError("Description is required.")

    if priority not in SLA_TARGETS:
        raise ValueError(f"Invalid priority: {priority}")

    with transaction() as connection:
        requester = connection.execute(
            "SELECT user_id, is_active FROM users WHERE user_id = ?",
            (requester_id,),
        ).fetchone()

        if requester is None or not requester["is_active"]:
            raise ValueError("Requester must be an active user.")

        if actor_user_id is not None:
            _require_actor(connection, actor_user_id)
            changed_by = actor_user_id
        else:
            changed_by = requester_id

        category = connection.execute(
            "SELECT category_id FROM categories WHERE category_id = ? AND is_active = 1",
            (category_id,),
        ).fetchone()

        if category is None:
            raise ValueError("Category does not exist or is inactive.")

        if assigned_to_user_id is not None:
            _require_actor(connection, assigned_to_user_id)

        incident_id = _next_incident_id(connection)
        timestamp = _utc_now()
        response_target, resolution_target = SLA_TARGETS[priority]
        status = "Assigned" if assigned_to_user_id is not None else "New"

        repository.create_incident_record(
            connection,
            {
                "incident_id": incident_id,
                "title": title.strip(),
                "description": description.strip(),
                "category_id": category_id,
                "priority": priority,
                "status": status,
                "requester_id": requester_id,
                "assigned_to_user_id": assigned_to_user_id,
                "asset_id": asset_id,
                "created_at": timestamp,
                "updated_at": timestamp,
            },
        )

        repository.create_incident_sla(
            connection,
            incident_id,
            response_target,
            resolution_target,
        )

        _record_history(
            connection,
            incident_id=incident_id,
            status=status,
            action="created",
            actor_id=changed_by,
            timestamp=timestamp,
            new_assignee_id=assigned_to_user_id,
            changes={
                "priority": priority,
                "assigned_to_user_id": assigned_to_user_id,
            },
        )

        return incident_id


def assign_incident(
    incident_id: str,
    assignee_id: int,
    actor_user_id: int,
    reason: str | None = None,
) -> None:
    """Assign or reassign an incident to an active analyst or admin."""
    with transaction() as connection:
        _require_actor(connection, actor_user_id)
        _require_actor(connection, assignee_id)

        incident = _get_incident(connection, incident_id)

        if incident is None:
            raise ValueError("Incident not found.")

        if incident["status"] in ("Resolved", "Closed"):
            raise ValueError("Resolved or closed incidents cannot be assigned.")

        previous_assignee = incident["assigned_to_user_id"]
        previous_status = incident["status"]
        timestamp = _utc_now()
        new_status = "Assigned" if previous_status == "New" else previous_status

        updates = {
            "assigned_to_user_id": assignee_id,
            "updated_at": timestamp,
        }

        if new_status != previous_status:
            updates["status"] = new_status

        repository.update_incident_record(
            connection, incident_id, updates
        )

        _record_history(
            connection,
            incident_id=incident_id,
            status=new_status,
            action="assigned" if previous_assignee is None else "reassigned",
            actor_id=actor_user_id,
            timestamp=timestamp,
            previous_status=previous_status,
            previous_assignee_id=previous_assignee,
            new_assignee_id=assignee_id,
            reason=reason,
        )


def transition_incident(
    incident_id: str,
    new_status: str,
    actor_user_id: int,
    *,
    reason: str | None = None,
    resolution_notes: str | None = None,
    root_cause: str | None = None,
) -> None:
    """Apply a valid incident lifecycle transition."""
    with transaction() as connection:
        _require_actor(connection, actor_user_id)

        incident = _get_incident(connection, incident_id)

        if incident is None:
            raise ValueError("Incident not found.")

        previous_status = incident["status"]

        if new_status not in ALLOWED_TRANSITIONS.get(previous_status, set()):
            raise ValueError(
                f"Invalid transition: {previous_status} -> {new_status}"
            )

        if new_status in ("Assigned", "In Progress", "Pending", "Resolved"):
            _require_active_assignee(
                connection,
                incident["assigned_to_user_id"],
            )

        if new_status == "Pending" and not (reason and reason.strip()):
            raise ValueError("A pending reason is required.")

        timestamp = _utc_now()
        updates: dict[str, Any] = {
            "status": new_status,
            "updated_at": timestamp,
        }
        action = "status_changed"

        if new_status == "Pending":
            updates["pending_reason"] = reason.strip()

        elif new_status == "In Progress":
            updates["pending_reason"] = None

            if previous_status == "Resolved":
                updates["resolved_at"] = None
                updates["resolution_notes"] = None
                updates["root_cause"] = None
                action = "reopened"

        elif new_status == "Resolved":
            if not resolution_notes or not resolution_notes.strip():
                raise ValueError("Resolution notes are required.")

            updates["resolved_at"] = timestamp
            updates["resolution_notes"] = resolution_notes.strip()
            updates["root_cause"] = (
                root_cause.strip() if root_cause else None
            )
            updates["pending_reason"] = None
            action = "resolved"

            connection.execute(
                """
                UPDATE incident_sla
                SET
                    first_response_at = COALESCE(first_response_at, ?),
                    first_resolved_at = COALESCE(first_resolved_at, ?)
                WHERE incident_id = ?
                """,
                (timestamp, timestamp, incident_id),
            )

        elif new_status == "Closed":
            updates["closed_at"] = timestamp
            action = "closed"

        repository.update_incident_record(
            connection, incident_id, updates
        )

        _record_history(
            connection,
            incident_id=incident_id,
            status=new_status,
            action=action,
            actor_id=actor_user_id,
            timestamp=timestamp,
            previous_status=previous_status,
            reason=reason,
            changes=updates,
        )


def record_first_response(
    incident_id: str,
    actor_user_id: int,
) -> None:
    """Record the first explicit analyst response without resetting it."""
    with transaction() as connection:
        _require_actor(connection, actor_user_id)

        incident = _get_incident(connection, incident_id)

        if incident is None:
            raise ValueError("Incident not found.")

        if incident["status"] in ("Resolved", "Closed"):
            raise ValueError("Cannot record a response on a completed incident.")

        _require_active_assignee(
            connection,
            incident["assigned_to_user_id"],
        )

        timestamp = _utc_now()

        cursor = connection.execute(
            """
            UPDATE incident_sla
            SET first_response_at = ?
            WHERE incident_id = ?
              AND first_response_at IS NULL
            """,
            (timestamp, incident_id),
        )

        if cursor.rowcount:
            repository.update_incident_record(
                connection,
                incident_id,
                {"updated_at": timestamp},
            )

            _record_history(
                connection,
                incident_id=incident_id,
                status=incident["status"],
                action="details_updated",
                actor_id=actor_user_id,
                timestamp=timestamp,
                reason="First analyst response recorded.",
            )


def update_incident_priority(
    incident_id: str,
    priority: str,
    actor_user_id: int,
    reason: str | None = None,
) -> None:
    """Update priority without changing the original SLA targets."""
    if priority not in SLA_TARGETS:
        raise ValueError(f"Invalid priority: {priority}")

    with transaction() as connection:
        _require_actor(connection, actor_user_id)

        incident = _get_incident(connection, incident_id)

        if incident is None:
            raise ValueError("Incident not found.")

        if incident["status"] in ("Resolved", "Closed"):
            raise ValueError("Cannot change priority on a completed incident.")

        if incident["priority"] == priority:
            raise ValueError("Incident already has this priority.")

        timestamp = _utc_now()

        repository.update_incident_record(
            connection,
            incident_id,
            {"priority": priority, "updated_at": timestamp},
        )

        _record_history(
            connection,
            incident_id=incident_id,
            status=incident["status"],
            action="priority_changed",
            actor_id=actor_user_id,
            timestamp=timestamp,
            reason=reason,
            changes={
                "priority": {
                    "from": incident["priority"],
                    "to": priority,
                }
            },
        )


def get_incident(incident_id: str) -> dict[str, Any] | None:
    return repository.get_incident(incident_id)


def list_incidents(**filters: Any) -> list[dict[str, Any]]:
    return repository.list_incidents(**filters)


def get_incident_history(incident_id: str) -> list[dict[str, Any]]:
    return repository.get_incident_history(incident_id)


def get_incident_sla(incident_id: str) -> dict[str, Any] | None:
    return repository.get_incident_sla(incident_id)


def get_dashboard_data() -> dict[str, Any]:
    """Return operational KPIs and recent incidents from the database."""
    with transaction(immediate=False) as connection:
        row = connection.execute(
            """
            SELECT
                COUNT(*) AS total_incidents,
                COALESCE(SUM(
                    CASE WHEN i.status IN (
                        'New', 'Assigned', 'In Progress', 'Pending'
                    ) THEN 1 ELSE 0 END
                ), 0) AS open_incidents,
                COALESCE(SUM(
                    CASE WHEN i.status = 'In Progress'
                    THEN 1 ELSE 0 END
                ), 0) AS in_progress_incidents,
                COALESCE(SUM(
                    CASE WHEN i.status = 'Resolved'
                    THEN 1 ELSE 0 END
                ), 0) AS resolved_incidents,
                COALESCE(SUM(
                    CASE WHEN i.status = 'Closed'
                    THEN 1 ELSE 0 END
                ), 0) AS closed_incidents,
                COALESCE(SUM(
                    CASE WHEN i.status NOT IN ('Resolved', 'Closed')
                      AND s.overall_status = 'Breached'
                    THEN 1 ELSE 0 END
                ), 0) AS sla_breached,
                COALESCE(SUM(
                    CASE WHEN i.status NOT IN ('Resolved', 'Closed')
                      AND s.overall_status = 'At Risk'
                    THEN 1 ELSE 0 END
                ), 0) AS sla_at_risk
            FROM incidents i
            JOIN incident_sla_status s
              ON s.incident_id = i.incident_id
            """
        ).fetchone()

        recent_rows = connection.execute(
            f"""
            SELECT
                incident_record.*,
                s.overall_status,
                s.response_status,
                s.resolution_status
            FROM ({repository.INCIDENT_SELECT}) AS incident_record
            JOIN incident_sla_status s
              ON s.incident_id = incident_record.incident_id
            ORDER BY
                incident_record.created_at DESC,
                incident_record.incident_id DESC
            LIMIT 10
            """
        ).fetchall()

        return {
            "metrics": dict(row),
            "recent_incidents": [dict(incident) for incident in recent_rows],
        }


def get_incident_form_options() -> dict[str, list[dict[str, Any]]]:
    """Return active users, categories and available assets for incident forms."""
    with transaction(immediate=False) as connection:
        employees = connection.execute(
            """
            SELECT user_id, full_name, employee_id
            FROM users
            WHERE is_active = 1
              AND role = 'employee'
            ORDER BY full_name
            """
        ).fetchall()

        analysts = connection.execute(
            """
            SELECT user_id, full_name, employee_id
            FROM users
            WHERE is_active = 1
              AND role IN ('support_analyst', 'admin')
            ORDER BY full_name
            """
        ).fetchall()

        categories = connection.execute(
            """
            SELECT category_id, name
            FROM categories
            WHERE is_active = 1
            ORDER BY name
            """
        ).fetchall()

        assets = connection.execute(
            """
            SELECT asset_id, asset_type, serial_number
            FROM assets
            WHERE status = 'In Service'
            ORDER BY asset_id
            """
        ).fetchall()

        return {
            "employees": [dict(row) for row in employees],
            "analysts": [dict(row) for row in analysts],
            "categories": [dict(row) for row in categories],
            "assets": [dict(row) for row in assets],
        }
def get_analytics_data() -> dict[str, Any]:
    """Return database-backed incident distribution, trends and SLA analytics."""
    with transaction(immediate=False) as connection:
        status_rows = connection.execute("""
            SELECT status AS label, COUNT(*) AS count
            FROM incidents
            GROUP BY status
            ORDER BY count DESC, label
        """).fetchall()

        priority_rows = connection.execute("""
            SELECT priority AS label, COUNT(*) AS count
            FROM incidents
            GROUP BY priority
            ORDER BY CASE priority
                WHEN 'Critical' THEN 1
                WHEN 'High' THEN 2
                WHEN 'Medium' THEN 3
                WHEN 'Low' THEN 4
            END
        """).fetchall()

        category_rows = connection.execute("""
            SELECT c.name AS label, COUNT(i.incident_id) AS count
            FROM categories c
            LEFT JOIN incidents i ON i.category_id = c.category_id
            GROUP BY c.category_id, c.name
            ORDER BY count DESC, c.name
        """).fetchall()

        sla_rows = connection.execute("""
            SELECT overall_status AS label, COUNT(*) AS count
            FROM incident_sla_status
            GROUP BY overall_status
            ORDER BY CASE overall_status
                WHEN 'Breached' THEN 1
                WHEN 'At Risk' THEN 2
                WHEN 'On Track' THEN 3
                WHEN 'Met' THEN 4
            END
        """).fetchall()

        monthly_rows = connection.execute("""
            SELECT substr(created_at, 1, 7) AS month,
                   COUNT(*) AS incidents
            FROM incidents
            GROUP BY substr(created_at, 1, 7)
            ORDER BY month
        """).fetchall()

        summary = connection.execute("""
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(status IN (
                    'New', 'Assigned', 'In Progress', 'Pending'
                )), 0) AS open,
                COALESCE(SUM(status = 'Resolved'), 0) AS resolved,
                COALESCE(SUM(status = 'Closed'), 0) AS closed
            FROM incidents
        """).fetchone()

        return {
            "summary": dict(summary),
            "by_status": [dict(row) for row in status_rows],
            "by_priority": [dict(row) for row in priority_rows],
            "by_category": [dict(row) for row in category_rows],
            "by_sla": [dict(row) for row in sla_rows],
            "monthly_trend": [dict(row) for row in monthly_rows],
        }
