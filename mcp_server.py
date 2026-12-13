
from mcp.server.fastmcp import FastMCP

# Create the MCP server
mcp = FastMCP("Enterprise IT Support")

# Sample IT support tickets
TICKETS = {
    "TKT-101": {
        "issue": "Password reset request",
        "status": "Open",
        "priority": "High"
    },
    "TKT-102": {
        "issue": "Laptop security issue",
        "status": "In Progress",
        "priority": "Medium"
    },
    "TKT-103": {
        "issue": "Software installation request",
        "status": "Resolved",
        "priority": "Low"
    }
}


@mcp.tool()
def get_ticket_status(ticket_id: str) -> dict:
    """Retrieve the status of an IT support ticket."""

    ticket = TICKETS.get(ticket_id.upper())

    if ticket is None:
        return {
            "ticket_id": ticket_id,
            "message": "Ticket not found."
        }

    return {
        "ticket_id": ticket_id.upper(),
        **ticket
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")