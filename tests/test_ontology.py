
from rdflib import Literal, RDF

from ontology import IT, build_knowledge_graph


def test_knowledge_graph_creation():
    """Verify that the knowledge graph is created."""

    graph = build_knowledge_graph()

    assert graph is not None
    assert len(graph) == 13


def test_employee_uses_laptop():
    """Verify the employee-laptop relationship."""

    graph = build_knowledge_graph()

    assert (
        IT.Employee,
        IT.uses,
        IT.Laptop
    ) in graph


def test_laptop_protected_by_endpoint_security():
    """Verify the laptop security relationship."""

    graph = build_knowledge_graph()

    assert (
        IT.Laptop,
        IT.protected_by,
        IT.EndpointSecurity
    ) in graph


def test_support_team_manages_tickets():
    """Verify the support team relationship."""

    graph = build_knowledge_graph()

    assert (
        IT.SupportTeam,
        IT.manages,
        IT.SupportTickets
    ) in graph
