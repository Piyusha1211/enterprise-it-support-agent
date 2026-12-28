PRAGMA foreign_keys = ON;

CREATE TABLE users (
    user_id       INTEGER PRIMARY KEY,
    employee_id   TEXT NOT NULL UNIQUE,
    full_name     TEXT NOT NULL CHECK (length(trim(full_name)) > 0),
    email         TEXT NOT NULL COLLATE NOCASE UNIQUE,
    role          TEXT NOT NULL
                  CHECK (role IN ('employee', 'support_analyst', 'admin', 'system')),
    is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (
        strftime('%Y-%m-%dT%H:%M:%fZ', created_at) IS NOT NULL
        AND strftime('%Y-%m-%dT%H:%M:%fZ', created_at) = created_at
    )
) STRICT;

CREATE TABLE assets (
    asset_id          TEXT PRIMARY KEY,
    asset_type        TEXT NOT NULL
                      CHECK (asset_type IN
                          ('Laptop', 'Desktop', 'Mobile', 'Printer', 'Network', 'Other')),
    serial_number     TEXT UNIQUE,
    assigned_user_id  INTEGER REFERENCES users(user_id) ON DELETE RESTRICT,
    status            TEXT NOT NULL DEFAULT 'In Service'
                      CHECK (status IN ('In Service', 'In Stock', 'Under Repair', 'Retired')),
    created_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (
        strftime('%Y-%m-%dT%H:%M:%fZ', created_at) IS NOT NULL
        AND strftime('%Y-%m-%dT%H:%M:%fZ', created_at) = created_at
    )
) STRICT;

CREATE TABLE categories (
    category_id  INTEGER PRIMARY KEY,
    name         TEXT NOT NULL COLLATE NOCASE UNIQUE,
    description  TEXT,
    is_active    INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (
        strftime('%Y-%m-%dT%H:%M:%fZ', created_at) IS NOT NULL
        AND strftime('%Y-%m-%dT%H:%M:%fZ', created_at) = created_at
    )
) STRICT;

CREATE TABLE incidents (
    incident_id           TEXT PRIMARY KEY,
    title                 TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description           TEXT NOT NULL CHECK (length(trim(description)) > 0),
    category_id           INTEGER NOT NULL REFERENCES categories(category_id)
                                    ON DELETE RESTRICT,
    priority              TEXT NOT NULL
                          CHECK (priority IN ('Critical', 'High', 'Medium', 'Low')),
    status                TEXT NOT NULL DEFAULT 'New'
                          CHECK (status IN
                              ('New', 'Assigned', 'In Progress', 'Pending', 'Resolved', 'Closed')),
    requester_id          INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    assigned_to_user_id   INTEGER REFERENCES users(user_id) ON DELETE RESTRICT,
    asset_id              TEXT REFERENCES assets(asset_id) ON DELETE RESTRICT,
    created_at            TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at            TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    resolved_at           TEXT,
    closed_at             TEXT,
    pending_reason        TEXT,
    resolution_notes      TEXT,
    root_cause            TEXT,

    CHECK (
        strftime('%Y-%m-%dT%H:%M:%fZ', created_at) IS NOT NULL
        AND strftime('%Y-%m-%dT%H:%M:%fZ', created_at) = created_at
    ),
    CHECK (
        strftime('%Y-%m-%dT%H:%M:%fZ', updated_at) IS NOT NULL
        AND strftime('%Y-%m-%dT%H:%M:%fZ', updated_at) = updated_at
        AND julianday(updated_at) >= julianday(created_at)
    ),
    CHECK (
        resolved_at IS NULL OR (
            strftime('%Y-%m-%dT%H:%M:%fZ', resolved_at) IS NOT NULL
            AND strftime('%Y-%m-%dT%H:%M:%fZ', resolved_at) = resolved_at
            AND julianday(resolved_at) >= julianday(created_at)
        )
    ),
    CHECK (
        closed_at IS NULL OR (
            strftime('%Y-%m-%dT%H:%M:%fZ', closed_at) IS NOT NULL
            AND strftime('%Y-%m-%dT%H:%M:%fZ', closed_at) = closed_at
            AND julianday(closed_at) >= julianday(created_at)
        )
    ),
    CHECK (status NOT IN ('Assigned', 'In Progress', 'Pending')
           OR assigned_to_user_id IS NOT NULL),
    CHECK (
        (status IN ('Resolved', 'Closed')
         AND resolved_at IS NOT NULL
         AND resolution_notes IS NOT NULL
         AND length(trim(resolution_notes)) > 0)
        OR (status NOT IN ('Resolved', 'Closed') AND resolved_at IS NULL)
    ),
    CHECK ((status = 'Closed' AND closed_at IS NOT NULL)
           OR (status <> 'Closed' AND closed_at IS NULL)),
    CHECK (closed_at IS NULL OR julianday(closed_at) >= julianday(resolved_at)),
    CHECK (
        (status = 'Pending'
         AND pending_reason IS NOT NULL
         AND length(trim(pending_reason)) > 0)
        OR (status <> 'Pending' AND pending_reason IS NULL)
    )
) STRICT;

CREATE TABLE incident_history (
    history_id             INTEGER PRIMARY KEY,
    incident_id            TEXT NOT NULL REFERENCES incidents(incident_id)
                                     ON DELETE RESTRICT,
    previous_status        TEXT CHECK (previous_status IS NULL OR previous_status IN
                               ('New', 'Assigned', 'In Progress', 'Pending', 'Resolved', 'Closed')),
    new_status             TEXT NOT NULL CHECK (new_status IN
                               ('New', 'Assigned', 'In Progress', 'Pending', 'Resolved', 'Closed')),
    previous_assignee_id   INTEGER REFERENCES users(user_id) ON DELETE RESTRICT,
    new_assignee_id        INTEGER REFERENCES users(user_id) ON DELETE RESTRICT,
    action                 TEXT NOT NULL CHECK (action IN
                               ('created', 'assigned', 'reassigned', 'status_changed',
                                'resolved', 'reopened', 'closed', 'priority_changed',
                                'category_changed', 'asset_changed', 'details_updated')),
    reason                 TEXT,
    changes_json           TEXT NOT NULL DEFAULT '{}'
                           CHECK (json_valid(changes_json)),
    changed_by_user_id     INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    changed_at             TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK (
        strftime('%Y-%m-%dT%H:%M:%fZ', changed_at) IS NOT NULL
        AND strftime('%Y-%m-%dT%H:%M:%fZ', changed_at) = changed_at
    )
) STRICT;

-- On first resolution, the service must set first_response_at to the same
-- UTC timestamp as first_resolved_at when no first response was recorded.
CREATE TABLE incident_sla (
    incident_id               TEXT PRIMARY KEY REFERENCES incidents(incident_id)
                                        ON DELETE RESTRICT,
    response_target_minutes   INTEGER NOT NULL CHECK (response_target_minutes > 0),
    resolution_target_minutes INTEGER NOT NULL CHECK (resolution_target_minutes > 0),
    first_response_at         TEXT,
    first_resolved_at         TEXT,
    CHECK (
        first_response_at IS NULL OR (
            strftime('%Y-%m-%dT%H:%M:%fZ', first_response_at) IS NOT NULL
            AND strftime('%Y-%m-%dT%H:%M:%fZ', first_response_at) = first_response_at
        )
    ),
    CHECK (
        first_resolved_at IS NULL OR (
            strftime('%Y-%m-%dT%H:%M:%fZ', first_resolved_at) IS NOT NULL
            AND strftime('%Y-%m-%dT%H:%M:%fZ', first_resolved_at) = first_resolved_at
        )
    )
) STRICT;

CREATE INDEX idx_incidents_status_priority_created
    ON incidents(status, priority, created_at);
CREATE INDEX idx_incidents_assignee_status
    ON incidents(assigned_to_user_id, status);
CREATE INDEX idx_incidents_requester
    ON incidents(requester_id);
CREATE INDEX idx_incidents_category
    ON incidents(category_id);
CREATE INDEX idx_incidents_asset
    ON incidents(asset_id);
CREATE INDEX idx_history_incident_changed
    ON incident_history(incident_id, changed_at DESC);
CREATE INDEX idx_assets_assigned_user
    ON assets(assigned_user_id);

CREATE TRIGGER incidents_no_delete
BEFORE DELETE ON incidents
BEGIN
    SELECT RAISE(ABORT, 'Incidents cannot be deleted; close them instead');
END;

CREATE TRIGGER incidents_created_at_immutable
BEFORE UPDATE OF created_at ON incidents
WHEN NEW.created_at IS NOT OLD.created_at
BEGIN
    SELECT RAISE(ABORT, 'Incident creation time is immutable');
END;

CREATE TRIGGER incidents_validate_assignee_insert
BEFORE INSERT ON incidents
WHEN NEW.assigned_to_user_id IS NOT NULL
 AND NOT EXISTS (
     SELECT 1
     FROM users
     WHERE user_id = NEW.assigned_to_user_id
       AND is_active = 1
       AND role IN ('support_analyst', 'admin')
 )
BEGIN
    SELECT RAISE(ABORT, 'Assignee must be an active support analyst or admin');
END;

CREATE TRIGGER incidents_validate_assignee_update
BEFORE UPDATE OF assigned_to_user_id ON incidents
WHEN NEW.assigned_to_user_id IS NOT NULL
 AND NOT EXISTS (
     SELECT 1
     FROM users
     WHERE user_id = NEW.assigned_to_user_id
       AND is_active = 1
       AND role IN ('support_analyst', 'admin')
 )
BEGIN
    SELECT RAISE(ABORT, 'Assignee must be an active support analyst or admin');
END;

CREATE TRIGGER incident_history_validate_chronology
BEFORE INSERT ON incident_history
WHEN julianday(NEW.changed_at) <
     (SELECT julianday(created_at)
      FROM incidents
      WHERE incident_id = NEW.incident_id)
BEGIN
    SELECT RAISE(ABORT, 'History timestamp cannot precede incident creation');
END;

CREATE TRIGGER incident_history_no_update
BEFORE UPDATE ON incident_history
BEGIN
    SELECT RAISE(ABORT, 'Incident history is immutable');
END;

CREATE TRIGGER incident_history_no_delete
BEFORE DELETE ON incident_history
BEGIN
    SELECT RAISE(ABORT, 'Incident history is immutable');
END;

-- SLA targets are snapshots of priority at creation. Later priority changes
-- are recorded in history but do not recalculate these target values.
CREATE TRIGGER incident_sla_validate_insert
BEFORE INSERT ON incident_sla
WHEN NEW.first_response_at IS NOT NULL
  OR NEW.first_resolved_at IS NOT NULL
  OR NOT EXISTS (
      SELECT 1
      FROM incidents i
      WHERE i.incident_id = NEW.incident_id
        AND (
            (i.priority = 'Critical'
             AND NEW.response_target_minutes = 15
             AND NEW.resolution_target_minutes = 240)
            OR (i.priority = 'High'
                AND NEW.response_target_minutes = 60
                AND NEW.resolution_target_minutes = 480)
            OR (i.priority = 'Medium'
                AND NEW.response_target_minutes = 240
                AND NEW.resolution_target_minutes = 1440)
            OR (i.priority = 'Low'
                AND NEW.response_target_minutes = 480
                AND NEW.resolution_target_minutes = 4320)
        )
  )
BEGIN
    SELECT RAISE(ABORT, 'Invalid SLA snapshot for incident priority');
END;

CREATE TRIGGER incident_sla_validate_timestamps_insert
BEFORE INSERT ON incident_sla
WHEN (NEW.first_response_at IS NOT NULL
      AND julianday(NEW.first_response_at) <
          (SELECT julianday(created_at) FROM incidents
           WHERE incident_id = NEW.incident_id))
  OR (NEW.first_resolved_at IS NOT NULL
      AND julianday(NEW.first_resolved_at) <
          (SELECT julianday(created_at) FROM incidents
           WHERE incident_id = NEW.incident_id))
  OR (NEW.first_response_at IS NOT NULL
      AND NEW.first_resolved_at IS NOT NULL
      AND julianday(NEW.first_response_at) > julianday(NEW.first_resolved_at))
BEGIN
    SELECT RAISE(ABORT, 'Invalid SLA milestone chronology');
END;

CREATE TRIGGER incident_sla_protect_snapshot
BEFORE UPDATE ON incident_sla
WHEN NEW.response_target_minutes <> OLD.response_target_minutes
  OR NEW.resolution_target_minutes <> OLD.resolution_target_minutes
  OR (OLD.first_response_at IS NOT NULL
      AND NEW.first_response_at IS NOT OLD.first_response_at)
  OR (OLD.first_resolved_at IS NOT NULL
      AND NEW.first_resolved_at IS NOT OLD.first_resolved_at)
BEGIN
    SELECT RAISE(ABORT, 'SLA targets and recorded first milestones are immutable');
END;

CREATE TRIGGER incident_sla_validate_timestamps_update
BEFORE UPDATE OF first_response_at, first_resolved_at ON incident_sla
WHEN (NEW.first_response_at IS NOT NULL
      AND julianday(NEW.first_response_at) <
          (SELECT julianday(created_at) FROM incidents
           WHERE incident_id = NEW.incident_id))
  OR (NEW.first_resolved_at IS NOT NULL
      AND julianday(NEW.first_resolved_at) <
          (SELECT julianday(created_at) FROM incidents
           WHERE incident_id = NEW.incident_id))
  OR (NEW.first_response_at IS NOT NULL
      AND NEW.first_resolved_at IS NOT NULL
      AND julianday(NEW.first_response_at) > julianday(NEW.first_resolved_at))
BEGIN
    SELECT RAISE(ABORT, 'Invalid SLA milestone chronology');
END;

CREATE TRIGGER incident_sla_no_delete
BEFORE DELETE ON incident_sla
BEGIN
    SELECT RAISE(ABORT, 'Incident SLA records cannot be deleted');
END;

CREATE VIEW incident_sla_status AS
WITH deadlines AS (
    SELECT
        s.incident_id,
        i.status AS incident_status,
        s.response_target_minutes,
        s.resolution_target_minutes,
        s.first_response_at,
        s.first_resolved_at,
        julianday(i.created_at) AS created_jd,
        julianday(i.created_at) + s.response_target_minutes / 1440.0
            AS response_deadline_jd,
        julianday(i.created_at) + s.resolution_target_minutes / 1440.0
            AS resolution_deadline_jd,
        julianday('now') AS now_jd
    FROM incident_sla s
    JOIN incidents i ON i.incident_id = s.incident_id
),
measures AS (
    SELECT
        incident_id,
        incident_status,
        response_target_minutes,
        resolution_target_minutes,
        first_response_at,
        first_resolved_at,
        CASE
            WHEN first_response_at IS NOT NULL THEN
                CASE WHEN julianday(first_response_at) <= response_deadline_jd
                     THEN 'Met' ELSE 'Breached' END
            WHEN now_jd >= response_deadline_jd THEN 'Breached'
            WHEN now_jd >= created_jd + response_target_minutes * 0.8 / 1440.0
                THEN 'At Risk'
            ELSE 'On Track'
        END AS response_status,
        CASE
            WHEN first_resolved_at IS NOT NULL THEN
                CASE WHEN julianday(first_resolved_at) <= resolution_deadline_jd
                     THEN 'Met' ELSE 'Breached' END
            WHEN now_jd >= resolution_deadline_jd THEN 'Breached'
            WHEN now_jd >= created_jd + resolution_target_minutes * 0.8 / 1440.0
                THEN 'At Risk'
            ELSE 'On Track'
        END AS resolution_status
    FROM deadlines
)
SELECT
    incident_id,
    incident_status,
    response_target_minutes,
    resolution_target_minutes,
    first_response_at,
    first_resolved_at,
    response_status,
    resolution_status,
    CASE
        WHEN response_status = 'Breached' OR resolution_status = 'Breached'
            THEN 'Breached'
        WHEN response_status = 'At Risk' OR resolution_status = 'At Risk'
            THEN 'At Risk'
        WHEN response_status = 'Met' AND resolution_status = 'Met'
            THEN 'Met'
        ELSE 'On Track'
    END AS overall_status
FROM measures;
