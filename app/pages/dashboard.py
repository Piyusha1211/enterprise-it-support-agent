import sqlite3

import streamlit as st

from services.incident_service import get_dashboard_data

st.title("IT Support Operations")
st.caption("Enterprise incident management and service performance")

try:
    dashboard = get_dashboard_data()
    metrics = dashboard["metrics"]
    recent = dashboard["recent_incidents"]
except sqlite3.Error as exc:
    st.error(f"Unable to load dashboard data: {exc}")
    st.stop()

st.subheader("Incident Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Incidents", metrics["total_incidents"])
col2.metric("Open Incidents", metrics["open_incidents"])
col3.metric("In Progress", metrics["in_progress_incidents"])
col4.metric("Resolved", metrics["resolved_incidents"])

st.subheader("SLA Performance")

col1, col2, col3 = st.columns(3)

col1.metric("SLA Breached", metrics["sla_breached"])
col2.metric("SLA At Risk", metrics["sla_at_risk"])
col3.metric("Closed Incidents", metrics["closed_incidents"])

st.subheader("Recent Incidents")

if recent:
    display_columns = [
        "incident_id",
        "title",
        "category_name",
        "priority",
        "status",
        "assigned_to_name",
        "overall_status",
        "created_at",
    ]

    st.dataframe(
        [
            {column: incident.get(column) for column in display_columns}
            for incident in recent
        ],
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("No incidents have been recorded yet.")
