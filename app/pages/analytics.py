import sqlite3

import pandas as pd
import streamlit as st

from services.incident_service import get_analytics_data

st.title("Service Analytics")
st.caption("Incident trends, workload distribution and SLA performance.")

try:
    data = get_analytics_data()
except sqlite3.Error as exc:
    st.error(f"Unable to load analytics data: {exc}")
    st.stop()

summary = data["summary"]

st.subheader("Incident Overview")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Incidents", summary["total"])
c2.metric("Open Incidents", summary["open"])
c3.metric("Resolved", summary["resolved"])
c4.metric("Closed", summary["closed"])

st.divider()

st.subheader("Incident Distribution")
left, right = st.columns(2)

with left:
    st.markdown("**Incidents by Status**")
    if data["by_status"]:
        frame = pd.DataFrame(data["by_status"]).set_index("label")
        st.bar_chart(frame["count"])
        st.dataframe(data["by_status"], hide_index=True, use_container_width=True)
    else:
        st.info("No incident data available.")

with right:
    st.markdown("**Incidents by Priority**")
    if data["by_priority"]:
        frame = pd.DataFrame(data["by_priority"]).set_index("label")
        st.bar_chart(frame["count"])
        st.dataframe(data["by_priority"], hide_index=True, use_container_width=True)
    else:
        st.info("No incident data available.")

st.divider()

st.subheader("Category Analysis")
if data["by_category"] and any(row["count"] for row in data["by_category"]):
    frame = pd.DataFrame(data["by_category"])
    frame = frame[frame["count"] > 0].set_index("label")
    st.bar_chart(frame["count"])
else:
    st.info("No category-level incident data available.")

st.divider()

st.subheader("SLA Performance")
if data["by_sla"]:
    left, right = st.columns([1, 1])
    with left:
        st.bar_chart(pd.DataFrame(data["by_sla"]).set_index("label")["count"])
    with right:
        st.dataframe(data["by_sla"], hide_index=True, use_container_width=True)
else:
    st.info("No SLA records available.")

st.divider()

st.subheader("Monthly Incident Trend")
if data["monthly_trend"]:
    trend = pd.DataFrame(data["monthly_trend"]).set_index("month")
    st.line_chart(trend["incidents"])
else:
    st.info("No historical incident data available.")

st.caption(
    "Analytics are calculated from the SQLite incident records. "
    "SLA classifications use the existing incident_sla_status database view."
)
