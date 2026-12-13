
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, RDFS, URIRef


# --------------------------------------------------
# 1. PROJECT PATH
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

OUTPUT_FILE = BASE_DIR / "it_knowledge_graph.ttl"


# --------------------------------------------------
# 2. DEFINE RDF NAMESPACE
# --------------------------------------------------

IT = Namespace("http://example.org/enterprise-it/")


# --------------------------------------------------
# 3. CREATE KNOWLEDGE GRAPH
# --------------------------------------------------

def build_knowledge_graph() -> Graph:
    """Create an RDF knowledge graph for IT support."""

    graph = Graph()

    graph.bind("it", IT)
    graph.bind("rdfs", RDFS)

    # Define entities
    employee = IT.Employee
    laptop = IT.Laptop
    endpoint_security = IT.EndpointSecurity
    support_team = IT.SupportTeam
    support_tickets = IT.SupportTickets

    # Define entity types
    graph.add((employee, RDF.type, IT.Person))
    graph.add((laptop, RDF.type, IT.Device))
    graph.add((endpoint_security, RDF.type, IT.SecuritySoftware))
    graph.add((support_team, RDF.type, IT.Team))
    graph.add((support_tickets, RDF.type, IT.SupportResource))

    # Define relationships
    graph.add((employee, IT.uses, laptop))

    graph.add((
        laptop,
        IT.protected_by,
        endpoint_security
    ))

    graph.add((
        support_team,
        IT.manages,
        support_tickets
    ))

    # Add human-readable labels
    graph.add((
        employee,
        RDFS.label,
        Literal("Employee")
    ))

    graph.add((
        laptop,
        RDFS.label,
        Literal("Company Laptop")
    ))

    graph.add((
        endpoint_security,
        RDFS.label,
        Literal("Endpoint Security")
    ))

    graph.add((
        support_team,
        RDFS.label,
        Literal("IT Support Team")
    ))

    graph.add((
        support_tickets,
        RDFS.label,
        Literal("IT Support Tickets")
    ))

    return graph


# --------------------------------------------------
# 4. QUERY KNOWLEDGE GRAPH USING SPARQL
# --------------------------------------------------

def query_knowledge_graph(graph: Graph) -> None:
    """Retrieve relationships from the knowledge graph."""

    query = """
    PREFIX it: <http://example.org/enterprise-it/>
    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

    SELECT ?subjectLabel ?relationship ?objectLabel

    WHERE {
        ?subject ?predicate ?object .

        ?subject rdfs:label ?subjectLabel .
        ?object rdfs:label ?objectLabel .

        FILTER (
            ?predicate = it:uses ||
            ?predicate = it:protected_by ||
            ?predicate = it:manages
        )

        BIND(STR(?predicate) AS ?relationship)
    }

    ORDER BY ?subjectLabel
    """

    results = graph.query(query)

    print("\nKnowledge Graph Relationships:")

    for row in results:
        relationship = str(row.relationship).split("/")[-1]

        print(
            f"{row.subjectLabel} "
            f"--[{relationship}]--> "
            f"{row.objectLabel}"
        )


# --------------------------------------------------
# 5. SAVE KNOWLEDGE GRAPH
# --------------------------------------------------

def save_knowledge_graph(graph: Graph) -> None:
    """Save the graph as an RDF Turtle file."""

    graph.serialize(
        destination=str(OUTPUT_FILE),
        format="turtle"
    )

    print(f"\nKnowledge graph saved to: {OUTPUT_FILE}")


# --------------------------------------------------
# 6. MAIN EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    knowledge_graph = build_knowledge_graph()

    print("Enterprise IT Knowledge Graph")
    print("--------------------------------")

    print(
        f"Total RDF triples: {len(knowledge_graph)}"
    )

    query_knowledge_graph(knowledge_graph)

    save_knowledge_graph(knowledge_graph)
