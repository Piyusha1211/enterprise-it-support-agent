import sqlite3

import streamlit as st

from services.incident_service import (
    create_incident,
    get_incident_form_options,
    list_incidents,
)

st.title("Incident Management")
st.caption("Create, search and monitor IT support incidents.")

try:
    options = get_incident_form_options()
except sqlite3.Error as exc:
    st.error(f"Unable to load incident form options: {exc}")
    st.stop()

with st.expander("＋ Create New Incident", expanded=False):
    if not options["employees"] or not options["categories"]:
        st.info(
            "You need at least one active employee and one active "
            "incident category before creating an incident."
        )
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

                analyst_options = [None, *options["analysts"]]

                assignee = st.selectbox(
                    "Assign to analyst (optional)",
                    analyst_options,
                    format_func=lambda item: (
                        "Unassigned"
                        if item is None
                        else f'{item["full_name"]} ({item["employee_id"]})'
                    ),
                )

            asset_options = [None, *options["assets"]]

            asset = st.selectbox(
                "Related asset (optional)",
                asset_options,
                format_func=lambda item: (
                    "No asset linked"
                    if item is None
                    else f'{item["asset_id"]} — {item["asset_type"]}'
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
                            title=title,
                            description=description,
                            category_id=category["category_id"],
                            priority=priority,
                            requester_id=requester["user_id"],
                            assigned_to_user_id=(
                                assignee["user_id"] if assignee else None
                            ),
                            asset_id=asset["asset_id"] if asset else None,
                        )

                        st.success(
                            f"Incident {incident_id} created successfully."
                        )
                        st.rerun()

                    except (sqlite3.Error, ValueError) as exc:
                        st.error(f"Incident creation failed: {exc}")

st.divider()

st.subheader("Incident Register")

col1, col2, col3 = st.columns(3)

with col1:
    status_filter = st.selectbox(
        "Status",
        [
            "All",
            "New",
            "Assigned",
            "In Progress",
            "Pending",
            "Resolved",
            "Closed",
        ],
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

    if incidents:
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

        st.dataframe(
            [
                {
                    column: incident.get(column)
                    for column in display_columns
                }
                for incident in incidents
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No incidents match the selected filters.")

except sqlite3.Error as exc:
    st.error(f"Unable to load incidents: {exc}")