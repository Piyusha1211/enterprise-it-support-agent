
from datetime import datetime, timedelta, timezone

import pytest

from database.connection import transaction
from database.initialize import initialize_database
from database.repositories.incident_repository import (
    create_incident_history,
    create_incident_record,
    create_incident_sla,
    get_incident,
    get_incident_history,
    get_incident_sla,
    list_incidents,
    update_incident_record,
)


def utc_now():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


@pytest.fixture
def seeded_database(monkeypatch, tmp_path):
    database_path = tmp_path / "support.db"
    monkeypatch.setenv("ENTERPRISE_IT_DB_PATH", str(database_path))

    initialize_database()

    with transaction() as connection:
        connection.execute(
            """
            INSERT INTO users
                (employee_id, full_name, email, role)
            VALUES
                ('EMP001', 'Test Employee', 'employee@test.com', 'employee'),
                ('EMP002', 'Test Analyst', 'analyst@test.com', 'support_analyst')
            """
        )

        connection.execute(
            "INSERT INTO categories (name) VALUES ('Hardware')"
        )

        connection.execute(
            """
            INSERT INTO incidents (
                incident_id, title, description, category_id,
                priority, status, requester_id, assigned_to_user_id
            )
            VALUES (
                'INC-1001', 'Laptop issue', 'Laptop not starting',
                1, 'Medium', 'In Progress', 1, 2
            )
            """
        )

        connection.execute(
            """
            INSERT INTO incident_sla (
                incident_id,
                response_target_minutes,
                resolution_target_minutes
            )
            VALUES ('INC-1001', 240, 1440)
            """
        )

        connection.execute(
            """
            INSERT INTO incident_history (
                incident_id, previous_status, new_status,
                action, changed_by_user_id
            )
            VALUES (
                'INC-1001', NULL, 'New', 'created', 1
            )
            """
        )

        connection.execute(
            """
            INSERT INTO incident_history (
                incident_id, previous_status, new_status,
                previous_assignee_id, new_assignee_id,
                action, changed_by_user_id
            )
            VALUES (
                'INC-1001', 'New', 'In Progress',
                NULL, 2, 'status_changed', 2
            )
            """
        )

    return database_path


def test_get_incident(seeded_database):
    incident = get_incident("INC-1001")

    assert incident is not None
    assert incident["incident_id"] == "INC-1001"
    assert incident["title"] == "Laptop issue"
    assert incident["category_name"] == "Hardware"
    assert incident["requester_name"] == "Test Employee"
    assert incident["assigned_to_name"] == "Test Analyst"


def test_get_missing_incident(seeded_database):
    assert get_incident("INC-9999") is None


def test_list_incidents_with_filters(seeded_database):
    incidents = list_incidents(
        status="In Progress",
        priority="Medium",
    )

    assert len(incidents) == 1
    assert incidents[0]["incident_id"] == "INC-1001"


def test_list_incidents_pagination_validation(seeded_database):
    with pytest.raises(ValueError):
        list_incidents(limit=0)

    with pytest.raises(ValueError):
        list_incidents(limit=501)

    with pytest.raises(ValueError):
        list_incidents(offset=-1)


def test_get_incident_history(seeded_database):
    history = get_incident_history("INC-1001")

    assert len(history) == 2
    assert history[0]["action"] == "created"
    assert history[0]["new_status"] == "New"
    assert history[0]["changed_by_name"] == "Test Employee"
    assert history[1]["action"] == "status_changed"
    assert history[1]["previous_status"] == "New"
    assert history[1]["new_status"] == "In Progress"
    assert history[1]["previous_assignee_id"] is None
    assert history[1]["new_assignee_id"] == 2
    assert history[1]["changed_by_name"] == "Test Analyst"


def test_get_incident_sla(seeded_database):
    sla = get_incident_sla("INC-1001")

    assert sla is not None
    assert sla["incident_id"] == "INC-1001"
    assert sla["incident_status"] == "In Progress"
    assert sla["response_target_minutes"] == 240
    assert sla["resolution_target_minutes"] == 1440
    assert sla["response_status"] in (
        "On Track", "At Risk", "Breached", "Met"
    )
    assert sla["resolution_status"] in (
        "On Track", "At Risk", "Breached", "Met"
    )


def test_get_missing_incident_sla(seeded_database):
    assert get_incident_sla("INC-9999") is None


def test_create_incident_with_sla_and_history(seeded_database):
    timestamp = utc_now()

    with transaction() as connection:
        incident_data = {
            "incident_id": "INC-1002",
            "title": "Network connectivity issue",
            "description": "Employee cannot access network",
            "category_id": 1,
            "priority": "Medium",
            "status": "New",
            "requester_id": 1,
            "created_at": timestamp,
            "updated_at": timestamp,
        }

        assert create_incident_record(connection, incident_data) == "INC-1002"
        create_incident_sla(connection, "INC-1002", 240, 1440)
        history_id = create_incident_history(
            connection,
            incident_id="INC-1002",
            new_status="New",
            action="created",
            changed_by_user_id=1,
            changed_at=timestamp,
        )
        assert history_id > 0

    incident = get_incident("INC-1002")
    assert incident is not None
    assert incident["title"] == "Network connectivity issue"

    sla = get_incident_sla("INC-1002")
    assert sla is not None
    assert sla["response_target_minutes"] == 240
    assert sla["resolution_target_minutes"] == 1440

    history = get_incident_history("INC-1002")
    assert len(history) == 1
    assert history[0]["action"] == "created"


def test_update_incident_record(seeded_database):
    updated_at = (
        datetime.now(timezone.utc) + timedelta(seconds=1)
    ).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    with transaction() as connection:
        updated = update_incident_record(
            connection,
            "INC-1001",
            {"title": "Updated laptop issue", "updated_at": updated_at},
        )

    assert updated is True
    assert get_incident("INC-1001")["title"] == "Updated laptop issue"


def test_update_missing_incident(seeded_database):
    with transaction() as connection:
        updated = update_incident_record(
            connection,
            "INC-9999",
            {"title": "Does not exist"},
        )

    assert updated is False


def test_write_operations_validate_required_fields(seeded_database):
    with transaction() as connection:
        with pytest.raises(ValueError, match="Missing incident fields"):
            create_incident_record(connection, {"incident_id": "INC-1002"})

        with pytest.raises(ValueError, match="At least one incident field"):
            update_incident_record(connection, "INC-1001", {})


def test_write_operations_reject_unsupported_fields(seeded_database):
    with transaction() as connection:
        with pytest.raises(ValueError):
            create_incident_record(
                connection,
                {
                    "incident_id": "INC-1002",
                    "title": "Test",
                    "description": "Test description",
                    "category_id": 1,
                    "priority": "Medium",
                    "requester_id": 1,
                    "created_at": utc_now(),
                    "updated_at": utc_now(),
                    "unauthorised_field": "invalid",
                },
            )

        with pytest.raises(ValueError):
            update_incident_record(
                connection,
                "INC-1001",
                {"incident_id": "INC-9999"},
            )


def test_write_operations_use_caller_transaction(seeded_database):
    timestamp = utc_now()

    with pytest.raises(RuntimeError, match="Simulated service failure"):
        with transaction() as connection:
            create_incident_record(
                connection,
                {
                    "incident_id": "INC-1002",
                    "title": "Rollback test",
                    "description": "Testing transaction rollback",
                    "category_id": 1,
                    "priority": "Medium",
                    "requester_id": 1,
                    "created_at": timestamp,
                    "updated_at": timestamp,
                },
            )
            create_incident_sla(connection, "INC-1002", 240, 1440)
            create_incident_history(
                connection,
                incident_id="INC-1002",
                new_status="New",
                action="created",
                changed_by_user_id=1,
                changed_at=timestamp,
            )
            raise RuntimeError("Simulated service failure")

    assert get_incident("INC-1002") is None
    assert get_incident_sla("INC-1002") is None
    assert get_incident_history("INC-1002") == []