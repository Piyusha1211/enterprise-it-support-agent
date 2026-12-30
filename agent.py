import asyncio
import re
import sys
from pathlib import Path
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from rag.retrieval import retrieve_documents
from services.incident_service import get_incident, get_incident_sla

BASE_DIR = Path(__file__).resolve().parent


class AgentState(TypedDict):
    query: str
    answer: str
    sources: list[str]


def route_question(state: AgentState) -> str:
    query = state["query"].lower()

    if re.search(r"\bINC-\d+\b", query, re.IGNORECASE):
        return "incident"

    if "ticket" in query or re.search(r"\bTKT-\d+\b", query, re.IGNORECASE):
        return "ticket"

    return "policy"


def policy_node(state: AgentState) -> dict:
    documents = retrieve_documents(state["query"], top_k=2)

    if not documents:
        return {
            "answer": "I could not find a relevant IT policy. Please contact the IT support team.",
            "sources": [],
        }

    return {
        "answer": "\n\n".join(doc["text"] for doc in documents),
        "sources": [doc["source"] for doc in documents],
    }


def incident_node(state: AgentState) -> dict:
    match = re.search(r"\bINC-\d+\b", state["query"], re.IGNORECASE)
    incident_id = match.group(0).upper() if match else ""

    incident = get_incident(incident_id)

    if not incident:
        return {
            "answer": f"Incident {incident_id} was not found in the incident management database.",
            "sources": ["SQLite incident service"],
        }

    sla = get_incident_sla(incident_id)

    fields = [
        f"Incident: {incident.get('incident_id', incident_id)}",
        f"Title: {incident.get('title', 'Not available')}",
        f"Description: {incident.get('description', 'Not available')}",
        f"Status: {incident.get('status', 'Not available')}",
        f"Priority: {incident.get('priority', 'Not available')}",
        f"Category: {incident.get('category_name', 'Not available')}",
        f"Requester: {incident.get('requester_name', 'Not available')}",
        f"Assigned analyst: {incident.get('assigned_to_name', 'Unassigned')}",
    ]

    if sla:
        fields.extend([
            f"SLA response: {sla.get('response_status', 'Not available')}",
            f"SLA resolution: {sla.get('resolution_status', 'Not available')}",
            f"Overall SLA: {sla.get('overall_status', 'Not available')}",
        ])

    return {
        "answer": "\n".join(fields),
        "sources": ["SQLite incident service", "incident_sla_status"],
    }


async def call_mcp_tool(ticket_id: str) -> dict:
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(BASE_DIR / "mcp_server.py")],
        env=None,
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(
                "get_ticket_status",
                arguments={"ticket_id": ticket_id},
            )

            if result.isError:
                raise RuntimeError("MCP ticket lookup failed.")

            response = [
                item.text for item in result.content if hasattr(item, "text")
            ]

            return {
                "response": "\n".join(response),
                "source": "MCP: get_ticket_status",
            }


async def ticket_node(state: AgentState) -> dict:
    match = re.search(r"\bTKT-\d+\b", state["query"], re.IGNORECASE)

    if not match:
        return {
            "answer": "Please provide a ticket ID, for example TKT-101.",
            "sources": [],
        }

    ticket_id = match.group(0).upper()

    try:
        result = await call_mcp_tool(ticket_id)
        return {
            "answer": result["response"],
            "sources": [result["source"]],
        }
    except Exception:
        return {
            "answer": "Unable to retrieve the legacy MCP ticket information.",
            "sources": [],
        }


workflow = StateGraph(AgentState)
workflow.add_node("policy", policy_node)
workflow.add_node("ticket", ticket_node)
workflow.add_node("incident", incident_node)

workflow.add_conditional_edges(
    START,
    route_question,
    {
        "policy": "policy",
        "ticket": "ticket",
        "incident": "incident",
    },
)

workflow.add_edge("policy", END)
workflow.add_edge("ticket", END)
workflow.add_edge("incident", END)

agent = workflow.compile()


async def main():
    print("Enterprise IT Support Agent")
    print("Type 'exit' to quit.")

    while True:
        query = input("\nEmployee: ").strip()

        if query.lower() in {"exit", "quit"}:
            break

        if not query:
            continue

        result = await agent.ainvoke({
            "query": query,
            "answer": "",
            "sources": [],
        })

        print("\nAgent:", result["answer"])
        print("Sources:", result["sources"])


if __name__ == "__main__":
    asyncio.run(main())
