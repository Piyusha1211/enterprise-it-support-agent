
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


BASE_DIR = Path(__file__).resolve().parent.parent


async def run_mcp_integration_test():
    """Test MCP server startup, tool discovery and ticket lookups."""

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(BASE_DIR / "mcp_server.py")],
        env=None
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:

            # Initialize MCP connection
            await session.initialize()

            # Verify tool discovery
            tools = await session.list_tools()
            tool_names = [tool.name for tool in tools.tools]

            assert "get_ticket_status" in tool_names

            # Test valid ticket
            valid_result = await session.call_tool(
                "get_ticket_status",
                arguments={"ticket_id": "TKT-101"}
            )

            assert not valid_result.isError

            valid_data = json.loads(valid_result.content[0].text)

            assert valid_data["ticket_id"] == "TKT-101"
            assert valid_data["status"] == "Open"
            assert valid_data["priority"] == "High"

            # Test invalid ticket
            invalid_result = await session.call_tool(
                "get_ticket_status",
                arguments={"ticket_id": "INVALID-999"}
            )

            assert not invalid_result.isError

            invalid_data = json.loads(invalid_result.content[0].text)

            assert invalid_data["message"] == "Ticket not found."


def test_mcp_server_integration():
    """Verify end-to-end MCP server functionality."""

    asyncio.run(run_mcp_integration_test())
