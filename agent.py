
import asyncio
import re
import sys

from pathlib import Path
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from rag.retrieval import retrieve_documents


# --------------------------------------------------
# 1. PROJECT PATH
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent


# --------------------------------------------------
# 2. DEFINE AGENT STATE
# --------------------------------------------------

class AgentState(TypedDict):
    query: str
    answer: str
    sources: list[str]


# --------------------------------------------------
# 3. ROUTE THE EMPLOYEE QUESTION
# --------------------------------------------------

def route_question(state: AgentState) -> str:
    """Decide whether the question needs RAG or MCP."""

    query = state["query"].lower()

    ticket_id = re.search(r"\bTKT-\d+\b", query, re.IGNORECASE)

    if "ticket" in query or ticket_id:
        return "ticket"

    return "policy"


# --------------------------------------------------
# 4. POLICY RETRIEVAL NODE
# --------------------------------------------------

def policy_node(state: AgentState) -> dict:
    """Retrieve relevant IT policy documents."""

    query = state["query"]

    documents = retrieve_documents(query, top_k=2)

    if not documents:
        return {
            "answer": (
                "I could not find a relevant IT policy. "
                "Please contact the IT support team."
            ),
            "sources": []
        }

    answer_parts = []

    sources = []

    for document in documents:
        answer_parts.append(document["text"])
        sources.append(document["source"])

    answer = "\n\n".join(answer_parts)

    return {
        "answer": answer,
        "sources": sources
    }


# --------------------------------------------------
# 5. MCP TICKET LOOKUP NODE
# --------------------------------------------------

async def call_mcp_tool(ticket_id: str) -> dict:
    """Connect to MCP server and retrieve ticket details."""

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(BASE_DIR / "mcp_server.py")],
        env=None
    )

    async with stdio_client(server_params) as (read, write):

        async with ClientSession(read, write) as session:

            await session.initialize()

            result = await session.call_tool(
                "get_ticket_status",
                arguments={"ticket_id": ticket_id}
            )

            if result.isError:
                raise RuntimeError("MCP ticket lookup failed.")

            response = []

            for content in result.content:
                if hasattr(content, "text"):
                    response.append(content.text)

            return {
                "response": "\n".join(response),
                "source": "MCP: get_ticket_status"
            }


async def ticket_node(state: AgentState) -> dict:
    """Process a ticket-related question."""

    query = state["query"]

    match = re.search(
        r"\bTKT-\d+\b",
        query,
        re.IGNORECASE
    )

    if not match:
        return {
            "answer": (
                "Please provide your ticket ID, "
                "for example TKT-101."
            ),
            "sources": []
        }

    ticket_id = match.group(0).upper()

    try:
        result = await call_mcp_tool(ticket_id)

        return {
            "answer": result["response"],
            "sources": [result["source"]]
        }

    except Exception as error:
        return {
            "answer": f"Unable to retrieve ticket information: {error}",
            "sources": []
        }


# --------------------------------------------------
# 6. BUILD LANGGRAPH WORKFLOW
# --------------------------------------------------

workflow = StateGraph(AgentState)

workflow.add_node("policy", policy_node)
workflow.add_node("ticket", ticket_node)

workflow.add_conditional_edges(
    START,
    route_question,
    {
        "policy": "policy",
        "ticket": "ticket"
    }
)

workflow.add_edge("policy", END)
workflow.add_edge("ticket", END)

agent = workflow.compile()


# --------------------------------------------------
# 7. RUN THE AGENT
# --------------------------------------------------

async def main():

    print("\nEnterprise IT Support Agent")
    print("Type 'exit' to quit.")

    while True:

        query = input("\nEmployee: ").strip()

        if query.lower() in ["exit", "quit"]:
            print("Agent stopped.")
            break

        if not query:
            print("Please enter a question.")
            continue

        initial_state = {
            "query": query,
            "answer": "",
            "sources": []
        }

        try:
            result = await agent.ainvoke(initial_state)

            print("\nAgent:")
            print(result["answer"])

            print("\nSources:")
            for source in result["sources"]:
                print("-", source)

        except Exception as error:
            print(f"\nAgent error: {error}")


if __name__ == "__main__":
    asyncio.run(main())
