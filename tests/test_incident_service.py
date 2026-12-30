
import pytest

from database.connection import transaction
from database.initialize import initialize_database
from services import incident_service as service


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
                ('EMP002', 'Test Analyst', 'analyst@test.com', 'support_analyst'),
                ('EMP003', 'Second Analyst', 'analyst2@test.com', 'support_analyst')
            """
        )
        connection.execute("INSERT INTO categories(name) VALUES ('Hardware')")
        connection.execute(
            """
            INSERT INTO incidents (
                incident_id, title, description, category_id, priority,
                status, requester_id, assigned_to_user_id
            )
            VALUES (
                'INC-1001', 'Laptop issue', 'Laptop not starting', 1,
                'Medium', 'In Progress', 1, 2
            )
            """
        )
        connection.execute(
            """
            INSERT INTO incident_sla (
                incident_id, response_target_minutes, resolution_target_minutes
            )
            VALUES ('INC-1001', 240, 1440)
            """
        )
        connection.execute(
            """
            INSERT INTO incident_history (
                incident_id, previous_status, new_status, action, changed_by_user_id
            )
            VALUES ('INC-1001', NULL, 'New', 'created', 1)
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
                'INC-1001', 'New', 'In Progress', NULL, 2,
                'status_changed', 2
            )
            """
        )

    return database_path


def test_create_incident_generates_sequential_ids(seeded_database):
    first_id = service.create_incident(
        title="New laptop issue",
        description="Laptop does not start.",
        category_id=1,
        priority="High",
        requester_id=1,
        assigned_to_user_id=2,
        actor_user_id=2,
    )

    second_id = service.create_incident(
        title="Another laptop issue",
        description="Laptop screen is blank.",
        category_id=1,
        priority="Medium",
        requester_id=1,
        actor_user_id=2,
    )

    assert first_id == "INC-1002"
    assert second_id == "INC-1003"

    incident = service.get_incident(first_id)
    assert incident["status"] == "Assigned"
    assert incident["assigned_to_user_id"] == 2


def test_create_incident_records_sla_and_history(seeded_database):
    incident_id = service.create_incident(
        title="Network issue",
        description="Network connection unavailable.",
        category_id=1,
        priority="Critical",
        requester_id=1,
        actor_user_id=2,
    )

    sla = service.get_incident_sla(incident_id)
    history = service.get_incident_history(incident_id)

    assert sla is not None
    assert sla["response_target_minutes"] == 15
    assert sla["resolution_target_minutes"] == 240

    assert len(history) == 1
    assert history[0]["action"] == "created"


def test_create_incident_rejects_invalid_priority(seeded_database):
    with pytest.raises(ValueError, match="Invalid priority"):
        service.create_incident(
            title="Invalid priority",
            description="Test incident.",
            category_id=1,
            priority="Urgent",
            requester_id=1,
        )


def test_create_incident_rejects_inactive_or_invalid_assignee(
    seeded_database,
):
    with pytest.raises(ValueError):
        service.create_incident(
            title="Invalid assignee",
            description="Test incident.",
            category_id=1,
            priority="Medium",
            requester_id=1,
            assigned_to_user_id=999,
            actor_user_id=2,
        )


def test_assign_incident(seeded_database):
    service.assign_incident(
        "INC-1001",
        assignee_id=3,
        actor_user_id=2,
        reason="Reassigned to the second analyst",
    )

    incident = service.get_incident("INC-1001")

    assert incident["status"] == "In Progress"
    assert incident["assigned_to_user_id"] == 3

    history = service.get_incident_history("INC-1001")
    assert history[-1]["action"] == "reassigned"
    assert history[-1]["previous_assignee_id"] == 2
    assert history[-1]["new_assignee_id"] == 3


def test_transition_incident_to_in_progress(seeded_database):
    incident_id = service.create_incident(
        title="New assigned issue",
        description="A new incident assigned to an analyst.",
        category_id=1,
        priority="Medium",
        requester_id=1,
        assigned_to_user_id=2,
        actor_user_id=2,
    )

    assert service.get_incident(incident_id)["status"] == "Assigned"

    service.transition_incident(
        incident_id,
        "In Progress",
        actor_user_id=2,
    )

    incident = service.get_incident(incident_id)
    assert incident["status"] == "In Progress"


def test_invalid_transition_is_rejected(seeded_database):
    with pytest.raises(ValueError, match="Invalid transition"):
        service.transition_incident(
            "INC-1001",
            "Closed",
            actor_user_id=2,
        )


def test_pending_requires_reason(seeded_database):
    with pytest.raises(ValueError, match="pending reason"):
        service.transition_incident(
            "INC-1001",
            "Pending",
            actor_user_id=2,
        )


def test_first_response_is_recorded_once(seeded_database):
    service.record_first_response("INC-1001", actor_user_id=2)
    first_sla = service.get_incident_sla("INC-1001")
    first_response = first_sla["first_response_at"]

    service.record_first_response("INC-1001", actor_user_id=2)
    second_sla = service.get_incident_sla("INC-1001")

    assert first_response is not None
    assert second_sla["first_response_at"] == first_response


def test_priority_change_preserves_sla_snapshot(seeded_database):
    before = service.get_incident_sla("INC-1001")

    service.update_incident_priority(
        "INC-1001",
        "Critical",
        actor_user_id=2,
        reason="Business impact increased",
    )

    incident = service.get_incident("INC-1001")
    after = service.get_incident_sla("INC-1001")

    assert incident["priority"] == "Critical"
    assert after["response_target_minutes"] == (
        before["response_target_minutes"]
    )
    assert after["resolution_target_minutes"] == (
        before["resolution_target_minutes"]
    )


def test_resolve_reopen_and_close_incident(seeded_database):
    service.transition_incident(
        "INC-1001",
        "Resolved",
        actor_user_id=2,
        resolution_notes="Replaced faulty hardware.",
        root_cause="Hardware failure",
    )

    resolved = service.get_incident("INC-1001")
    first_sla = service.get_incident_sla("INC-1001")

    assert resolved["status"] == "Resolved"
    assert resolved["resolved_at"] is not None
    assert first_sla["first_resolved_at"] is not None

    original_first_resolved = first_sla["first_resolved_at"]

    service.transition_incident(
        "INC-1001",
        "In Progress",
        actor_user_id=2,
        reason="Issue recurred",
    )

    reopened = service.get_incident("INC-1001")
    reopened_sla = service.get_incident_sla("INC-1001")

    assert reopened["status"] == "In Progress"
    assert reopened["resolved_at"] is None
    assert reopened_sla["first_resolved_at"] == original_first_resolved

    service.transition_incident(
        "INC-1001",
        "Resolved",
        actor_user_id=2,
        resolution_notes="Replaced hardware again.",
    )

    service.transition_incident(
        "INC-1001",
        "Closed",
        actor_user_id=2,
    )

    closed = service.get_incident("INC-1001")
    assert closed["status"] == "Closed"
    assert closed["closed_at"] is not None


def test_service_action_rejects_employee_actor(seeded_database):
    with pytest.raises(ValueError, match="Only support analysts"):
        service.update_incident_priority(
            "INC-1001",
            "High",
            actor_user_id=1,
        )


def test_failed_creation_rolls_back(seeded_database):
    with pytest.raises(ValueError):
        service.create_incident(
            title="Invalid category",
            description="Test rollback.",
            category_id=999,
            priority="Medium",
            requester_id=1,
            actor_user_id=2,
        )

    assert service.get_incident("INC-1002") is None


def test_get_dashboard_data_aggregates_incidents_and_includes_sla_status(
    seeded_database,
):
    dashboard = service.get_dashboard_data()
    metrics = dashboard["metrics"]
    recent = dashboard["recent_incidents"]

    assert metrics["total_incidents"] == 1
    assert metrics["open_incidents"] == 1
    assert metrics["in_progress_incidents"] == 1
    assert metrics["resolved_incidents"] == 0
    assert metrics["closed_incidents"] == 0
    assert metrics["sla_breached"] == 0
    assert metrics["sla_at_risk"] == 0

    assert len(recent) == 1
    incident = recent[0]
    sla = service.get_incident_sla(incident["incident_id"])
    assert sla is not None
    assert incident["overall_status"] == sla["overall_status"]
    assert incident["response_status"] == sla["response_status"]
    assert incident["resolution_status"] == sla["resolution_status"]


def test_get_dashboard_data_returns_zero_metrics_for_empty_database(
    monkeypatch,
    tmp_path,
):
    database_path = tmp_path / "empty-support.db"
    monkeypatch.setenv("ENTERPRISE_IT_DB_PATH", str(database_path))
    initialize_database()

    dashboard = service.get_dashboard_data()

    assert dashboard["metrics"] == {
        "total_incidents": 0,
        "open_incidents": 0,
        "in_progress_incidents": 0,
        "resolved_incidents": 0,
        "closed_incidents": 0,
        "sla_breached": 0,
        "sla_at_risk": 0,
    }
    assert dashboard["recent_incidents"] == []


def test_get_dashboard_data_limits_recent_incidents_to_ten(seeded_database):
    for index in range(11):
        service.create_incident(
            title=f"Additional incident {index}",
            description="Dashboard recency test.",
            category_id=1,
            priority="Medium",
            requester_id=1,
        )

    recent = service.get_dashboard_data()["recent_incidents"]

    assert len(recent) == 10
    assert recent[0]["incident_id"] == "INC-1012"
    assert recent[-1]["incident_id"] == "INC-1003"


def test_get_incident_form_options_only_lists_employees_as_requesters(
    seeded_database,
):
    options = service.get_incident_form_options()

    assert {employee["user_id"] for employee in options["employees"]} == {1}
    assert {analyst["user_id"] for analyst in options["analysts"]} == {2, 3}
