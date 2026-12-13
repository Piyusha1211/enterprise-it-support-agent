
import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


BASE_DIR = Path(__file__).resolve().parent


async def main():
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(BASE_DIR / "mcp_server.py")],
        env=None
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:

            await session.initialize()

            # Check available MCP tools
            tools = await session.list_tools()

            print("\nAvailable MCP tools:")
            for tool in tools.tools:
                print(f"- {tool.name}: {tool.description}")

            # Test an existing ticket
            print("\nTesting TKT-101:")
            result = await session.call_tool(
                "get_ticket_status",
                arguments={"ticket_id": "TKT-101"}
            )

            for content in result.content:
                if hasattr(content, "text"):
                    print(content.text)

            # Test a non-existing ticket
            print("\nTesting INVALID-999:")
            result = await session.call_tool(
                "get_ticket_status",
                arguments={"ticket_id": "INVALID-999"}
            )

            for content in result.content:
                if hasattr(content, "text"):
                    print(content.text)


if __name__ == "__main__":
    asyncio.run(main())
