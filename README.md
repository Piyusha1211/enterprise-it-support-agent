# Enterprise IT Support & Operations Intelligence Platform

A Python-based enterprise IT support operations prototype combining incident management, operational analytics and AI-assisted support workflows.

## Overview

This project demonstrates how enterprise IT support processes can be organised through a modular application architecture.

The platform combines a Streamlit interface, SQLite persistence, a dedicated incident service layer, SLA monitoring and AI technologies including LangGraph, Retrieval-Augmented Generation (RAG), Model Context Protocol (MCP) and RDF knowledge graphs.

## Key Capabilities

### Incident Management
- Structured incident records and lifecycle management.
- Incident creation, assignment and reassignment through service functions.
- Priority and status management.
- Immutable audit-history records.
- SLA response and resolution tracking.

### Operational Dashboard
- Live incident KPIs sourced from SQLite.
- Open, in-progress, resolved and closed incident metrics.
- SLA at-risk and breached indicators.
- Recent incident register.

### AI-Assisted IT Support
- LangGraph workflow orchestration.
- RAG-based IT policy retrieval using ChromaDB.
- MCP-based ticket lookup.
- RDF knowledge graph and SPARQL querying.

### Engineering and Quality
- Python and SQLite architecture.
- Shared service layer for business operations.
- Automated testing with pytest.
- GitHub Actions continuous integration.

## Technology Stack

Python | SQL | SQLite | Streamlit | LangGraph | ChromaDB | RAG | MCP | RDFLib | SPARQL | pytest | GitHub Actions

## Project Status

This is an actively developed portfolio prototype using synthetic development data.

The dashboard and incident register are implemented. Some incident-management operations are available through the service layer but are not yet exposed through the user interface.

Authentication, production integrations, deployment and production security controls are not implemented.

## Running the Application

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Initialize the database using the project's initialization module, then launch:

```bash
python -m streamlit run app.py
```

## Testing

Run the test suite:

```bash
python -m pytest -v
```

## Author

Piyusha Mahesh Satam

M.Sc. Data Science and Big Data Analytics
