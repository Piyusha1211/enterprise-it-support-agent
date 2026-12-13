
import asyncio

from agent import agent, route_question


def test_agent_compiles():
    """Verify that the LangGraph agent is compiled."""

    assert agent is not None
    assert hasattr(agent, "ainvoke")


def test_policy_question_routes_to_rag():
    """Verify that policy questions use RAG."""

    state = {
        "query": "How do I reset my company password?",
        "answer": "",
        "sources": []
    }

    assert route_question(state) == "policy"


def test_ticket_question_routes_to_mcp():
    """Verify that ticket questions use MCP."""

    state = {
        "query": "Check ticket TKT-101",
        "answer": "",
        "sources": []
    }

    assert route_question(state) == "ticket"


def test_mcp_ticket_lookup():
    """Verify that the agent retrieves a real sample ticket."""

    async def run_test():

        result = await agent.ainvoke({
            "query": "Check ticket TKT-101",
            "answer": "",
            "sources": []
        })

        assert "TKT-101" in result["answer"]
        assert "Open" in result["answer"]
        assert "MCP: get_ticket_status" in result["sources"]

    asyncio.run(run_test())
