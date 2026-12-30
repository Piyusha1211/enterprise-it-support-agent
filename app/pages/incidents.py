import sqlite3

import streamlit as st

from services.incident_service import (
    ALLOWED_TRANSITIONS,
    assign_incident,
    create_incident,
    get_incident,
    get_incident_form_options,
    get_incident_history,
    get_incident_sla,
    list_incidents,
    record_first_response,
    transition_incident,
    update_incident_priority,
)

st.title("Incident Management")
st.caption("Create, assign, manage and monitor IT support incidents.")

try:
    options = get_incident_form_options()
except sqlite3.Error as exc:
    st.error(f"Unable to load incident options: {exc}")
    st.stop()

if not options["analysts"]:
    st.warning("No active support analysts are available.")
    st.stop()

# Demo actor selection. This is not an authentication mechanism.
actor = st.selectbox(
    "Demo acting user (not authenticated)",
    options["analysts"],
    format_func=lambda item: (
        f'{item["full_name"]} ({item["employee_id"]})'
    ),
)
actor_id = actor["user_id"]

# ---------------------------------------------------------------------
# Incident creation
# ---------------------------------------------------------------------

with st.expander("＋ Create New Incident", expanded=False):
    if not options["employees"] or not options["categories"]:
        st.info("Active employees and categories are required.")
    else:
        with st.form("create_incident_form"):
            title = st.text_input("Incident title")
            description = st.text_area("Description")

            col1, col2 = st.columns(2)

            with col1:
                category = st.selectbox(
                    "Category",
                    options["categories"],
                    format_func=lambda item: item["name"],
                )
                priority = st.selectbox(
                    "Priority",
                    ["Critical", "High", "Medium", "Low"],
                )

            with col2:
                requester = st.selectbox(
                    "Requester",
                    options["employees"],
                    format_func=lambda item: (
                        f'{item["full_name"]} ({item["employee_id"]})'
                    ),
                )
                assignee = st.selectbox(
                    "Assign to analyst (optional)",
                    [None, *options["analysts"]],
                    format_func=lambda item: (
                        "Unassigned"
                        if item is None
                        else f'{item["full_name"]} ({item["employee_id"]})'
                    ),
                )

            asset = st.selectbox(
                "Related asset (optional)",
                [None, *options["assets"]],
                format_func=lambda item: (
                    "No asset linked"
                    if item is None
                    else f'{item["asset_id"]} - {item["asset_type"]}'
                ),
            )

            submitted = st.form_submit_button(
                "Create Incident",
                type="primary",
            )

            if submitted:
                if not title.strip() or not description.strip():
                    st.error("Title and description are required.")
                else:
                    try:
                        incident_id = create_incident(
                            title=title.strip(),
                            description=description.strip(),
                            category_id=category["category_id"],
                            priority=priority,
                            requester_id=requester["user_id"],
                            assigned_to_user_id=(
                                assignee["user_id"] if assignee else None
                            ),
                            asset_id=asset["asset_id"] if asset else None,
                            actor_user_id=actor_id,
                        )
                        st.success(f"Created incident {incident_id}.")
                        st.rerun()
                    except (sqlite3.Error, ValueError) as exc:
                        st.error(f"Incident creation failed: {exc}")

st.divider()

# ---------------------------------------------------------------------
# Incident register
# ---------------------------------------------------------------------

st.subheader("Incident Register")

col1, col2, col3 = st.columns(3)

with col1:
    status_filter = st.selectbox(
        "Status",
        ["All", "New", "Assigned", "In Progress",
         "Pending", "Resolved", "Closed"],
    )

with col2:
    priority_filter = st.selectbox(
        "Priority",
        ["All", "Critical", "High", "Medium", "Low"],
    )

with col3:
    search_text = st.text_input(
        "Search",
        placeholder="Incident ID or title",
    )

filters = {}

if status_filter != "All":
    filters["status"] = status_filter

if priority_filter != "All":
    filters["priority"] = priority_filter

try:
    incidents = list_incidents(**filters)

    if search_text.strip():
        term = search_text.strip().casefold()
        incidents = [
            item for item in incidents
            if term in item["incident_id"].casefold()
            or term in item["title"].casefold()
        ]

    st.caption(f"{len(incidents)} incident(s) found")

    display_columns = [
        "incident_id",
        "title",
        "category_name",
        "priority",
        "status",
        "requester_name",
        "assigned_to_name",
        "created_at",
    ]

    if incidents:
        st.dataframe(
            [
                {key: item.get(key) for key in display_columns}
                for item in incidents
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No incidents match the selected filters.")

except sqlite3.Error as exc:
    st.error(f"Unable to load incidents: {exc}")
    st.stop()

# ---------------------------------------------------------------------
# Incident details and lifecycle management
# ---------------------------------------------------------------------

st.divider()
st.subheader("Incident Details")

if not incidents:
    st.info("Create an incident to enable lifecycle management.")
    st.stop()

selected_id = st.selectbox(
    "Select incident",
    [item["incident_id"] for item in incidents],
)

try:
    incident = get_incident(selected_id)

    if not incident:
        st.warning("Incident no longer exists.")
        st.stop()

    st.markdown(f"### {incident['incident_id']} - {incident['title']}")
    st.write(incident["description"])

    col1, col2, col3 = st.columns(3)
    col1.metric("Status", incident["status"])
    col2.metric("Priority", incident["priority"])
    col3.metric("Category", incident.get("category_name", "N/A"))

    st.write(
        f"**Requester:** {incident.get('requester_name', 'N/A')}"
    )
    st.write(
        f"**Assigned analyst:** "
        f"{incident.get('assigned_to_name') or 'Unassigned'}"
    )

    # Assignment
    st.markdown("#### Assignment")

    with st.form("assignment_form"):
        assignee = st.selectbox(
            "Assign to",
            options["analysts"],
            format_func=lambda item: (
                f'{item["full_name"]} ({item["employee_id"]})'
            ),
        )
        assignment_reason = st.text_input("Assignment reason (optional)")
        assign_submitted = st.form_submit_button("Assign / Reassign")

    if assign_submitted:
        try:
            assign_incident(
                selected_id,
                assignee["user_id"],
                actor_id,
                reason=assignment_reason.strip() or None,
            )
            st.success("Assignment updated.")
            st.rerun()
        except (sqlite3.Error, ValueError) as exc:
            st.error(str(exc))

    # Priority
    if incident["status"] not in ("Resolved", "Closed"):
        st.markdown("#### Priority Management")

        with st.form("priority_form"):
            new_priority = st.selectbox(
                "New priority",
                ["Critical", "High", "Medium", "Low"],
                index=["Critical", "High", "Medium", "Low"].index(
                    incident["priority"]
                ),
            )
            priority_reason = st.text_input("Reason for priority change")
            priority_submitted = st.form_submit_button("Update Priority")

        if priority_submitted:
            try:
                update_incident_priority(
                    selected_id,
                    new_priority,
                    actor_id,
                    reason=priority_reason.strip() or None,
                )
                st.success("Priority updated.")
                st.rerun()
            except (sqlite3.Error, ValueError) as exc:
                st.error(str(exc))

    # First response
    if incident["status"] not in ("Resolved", "Closed"):
        st.markdown("#### First Response")

        if st.button("Record First Analyst Response"):
            try:
                record_first_response(selected_id, actor_id)
                st.success("First response recorded.")
                st.rerun()
            except (sqlite3.Error, ValueError) as exc:
                st.error(str(exc))

    # Status transition
    st.markdown("#### Status Management")

    allowed = sorted(ALLOWED_TRANSITIONS.get(incident["status"], set()))

    if allowed:
        with st.form("status_form"):
            new_status = st.selectbox("Next status", allowed)

            reason = ""
            resolution_notes = ""
            root_cause = ""

            if new_status == "Pending":
                reason = st.text_area("Pending reason (required)")

            if new_status == "Resolved":
                resolution_notes = st.text_area(
                    "Resolution notes (required)"
                )
                root_cause = st.text_area("Root cause (optional)")

            transition_submitted = st.form_submit_button(
                "Apply Status Change",
                type="primary",
            )

        if transition_submitted:
            try:
                transition_incident(
                    selected_id,
                    new_status,
                    actor_id,
                    reason=reason.strip() or None,
                    resolution_notes=resolution_notes.strip() or None,
                    root_cause=root_cause.strip() or None,
                )
                st.success(f"Incident status changed to {new_status}.")
                st.rerun()
            except (sqlite3.Error, ValueError) as exc:
                st.error(str(exc))
    else:
        st.info("No further status transitions are permitted.")

    # SLA
    st.divider()
    st.subheader("SLA Monitoring")

    sla = get_incident_sla(selected_id)

    if sla:
        st.json(sla)
    else:
        st.info("No SLA record is available.")

    # History
    st.divider()
    st.subheader("Incident Audit History")

    history = get_incident_history(selected_id)

    if history:
        st.dataframe(
            history,
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No audit history is available.")

except (sqlite3.Error, ValueError) as exc:
    st.error(f"Unable to load incident details: {exc}")
