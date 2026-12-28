import streamlit as st

st.set_page_config(
    page_title="Enterprise IT Support Operations",
    page_icon="🖥️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1.8rem;
            padding-bottom: 2rem;
        }

        [data-testid="stSidebar"] {
            border-right: 1px solid rgba(128, 128, 128, 0.2);
        }

        h1, h2, h3 {
            font-weight: 650;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

dashboard = st.Page(
    "app/pages/dashboard.py",
    title="Dashboard",
    icon=":material/dashboard:",
    default=True,
)

incidents = st.Page(
    "app/pages/incidents.py",
    title="Incidents",
    icon=":material/confirmation_number:",
)

analytics = st.Page(
    "app/pages/analytics.py",
    title="Analytics",
    icon=":material/analytics:",
)

assistant = st.Page(
    "app/pages/assistant.py",
    title="AI Assistant",
    icon=":material/smart_toy:",
)

navigation = st.navigation(
    {
        "IT OPERATIONS": [
            dashboard,
            incidents,
            analytics,
        ],
        "INTELLIGENCE": [
            assistant,
        ],
    }
)

navigation.run()