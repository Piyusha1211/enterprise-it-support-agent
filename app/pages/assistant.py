import asyncio

import streamlit as st

from agent import agent

st.title("AI Support Assistant")
st.caption("IT policy retrieval, incident intelligence and ticket lookup.")

st.info(
    "This assistant is read-only. It can retrieve policy information and "
    "incident details, but cannot modify incident records."
)

if "assistant_messages" not in st.session_state:
    st.session_state.assistant_messages = []

for message in st.session_state.assistant_messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("sources"):
            st.caption("Sources: " + ", ".join(message["sources"]))

query = st.chat_input(
    "Ask an IT policy question or enter an incident ID, e.g. INC-1002"
)

if query:
    st.session_state.assistant_messages.append({
        "role": "user",
        "content": query,
    })

    with st.chat_message("user"):
        st.markdown(query)

    with st.chat_message("assistant"):
        with st.spinner("Searching IT support information..."):
            try:
                result = asyncio.run(agent.ainvoke({
                    "query": query,
                    "answer": "",
                    "sources": [],
                }))

                answer = result.get("answer", "No response returned.")
                sources = result.get("sources", [])

                st.markdown(answer)

                if sources:
                    st.caption("Sources: " + ", ".join(sources))

                st.session_state.assistant_messages.append({
                    "role": "assistant",
                    "content": answer,
                    "sources": sources,
                })

            except Exception as exc:
                st.error(f"Unable to process the request: {exc}")
