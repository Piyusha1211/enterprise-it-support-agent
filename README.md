
# Enterprise IT Support Agent
### Agentic AI | Retrieval-Augmented Generation (RAG) | MCP | LangGraph | Knowledge Graphs

An intelligent IT support assistant that helps employees retrieve IT policies and check support ticket information through a modular AI-assisted workflow.

The project combines Retrieval-Augmented Generation (RAG), ChromaDB, LangGraph, Model Context Protocol (MCP), and RDFLib to demonstrate how enterprise IT support workflows can be organised and automated.

---

## Project Overview

Enterprise IT teams handle repetitive requests involving password resets, device security, software installation, and ticket status enquiries.

This project demonstrates a modular IT support assistant that:

- Retrieves relevant information from internal IT policy documents.
- Checks IT support ticket information through an MCP server.
- Routes employee questions through a LangGraph workflow.
- Represents IT entities and relationships using an RDF knowledge graph.
- Evaluates routing behaviour using a manually prepared test dataset.

The initial implementation uses rule-based routing. LLM-based reasoning and autonomous tool selection are potential future improvements.

---

## Key Features

### 1. Retrieval-Augmented Generation (RAG)
- Uses ChromaDB for vector storage.
- Uses Sentence Transformers for text embeddings.
- Retrieves relevant IT policy documents based on employee questions.
- Returns document references alongside retrieved content.

### 2. MCP Integration
- Implements an MCP server using FastMCP.
- Exposes a ticket lookup tool.
- Retrieves sample ticket details.
- Demonstrates communication between an MCP client and server.

### 3. LangGraph Workflow
- Uses StateGraph to organise the workflow.
- Routes policy questions to RAG.
- Routes ticket enquiries to MCP.
- Maintains query, answer, and source information in agent state.

### 4. RDF Knowledge Graph
- Uses RDFLib to represent IT entities.
- Models relationships between employees, devices, security software, and support teams.
- Uses SPARQL to query relationships.
- Exports the graph in Turtle format.

### 5. Testing and Evaluation
- Uses pytest for automated tests.
- Tests retrieval, routing, MCP integration, and knowledge graph relationships.
- Uses a golden dataset to calculate routing accuracy.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.13 | Main programming language |
| LangGraph | Workflow orchestration |
| ChromaDB | Vector database |
| Sentence Transformers | Text embeddings |
| MCP | Tool integration |
| RDFLib | Knowledge graph |
| SPARQL | Graph querying |
| pytest | Automated testing |
| Git and GitHub | Version control |
| GitHub Actions | Continuous integration |

---

## Project Architecture

```text
Employee Query
      |
      v
LangGraph Workflow
      |
      v
Rule-Based Router
      |
      +----------------------+
      |                      |
      v                      v
Policy Question        Ticket Question
      |                      |
      v                      v
RAG Retrieval          MCP Client
      |                      |
      v                      v
ChromaDB               MCP Server
      |                      |
      +----------+-----------+
                 |
                 v
          Agent Response
                 |
                 v
          Employee Output
```

The RDF knowledge graph is implemented as a separate supporting component.

---

## Project Structure

```text
enterprise-it-support-agent/
│
├── data/
│   ├── it_policies.txt
│   └── golden_dataset.json
│
├── rag/
│   ├── __init__.py
│   └── retrieval.py
│
├── tests/
│   ├── test_rag.py
│   ├── test_agent.py
│   └── test_ontology.py
│
├── .github/
│   └── workflows/
│       └── tests.yml
│
├── agent.py
├── mcp_server.py
├── ontology.py
├── evaluate.py
├── requirements.txt
├── README.md
└── .gitignore
```

Generated files such as the ChromaDB database and RDF Turtle export may also be created when running the application.

---

## Installation and Setup

### Prerequisites

- Python 3.13
- Git
- Visual Studio Code (recommended)

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-GITHUB-USERNAME/enterprise-it-support-agent.git

cd enterprise-it-support-agent
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate the environment

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 5. Run the application

```bash
python agent.py
```

---

## Example Queries

### Policy enquiries

```text
What should I do if I lose my company laptop?
How do I reset my company password?
What are the company laptop security requirements?
```

### Ticket enquiries

```text
Check ticket TKT-101
What is the status of TKT-102?
Can you check ticket TKT-103?
```

### Sample ticket records

| Ticket ID | Issue | Status | Priority |
|---|---|---|---|
| TKT-101 | Password reset | Open | High |
| TKT-102 | Laptop security | In Progress | Medium |
| TKT-103 | Software installation | Resolved | Low |

---

## Knowledge Graph

The project uses RDFLib to represent IT relationships.

Example:

```text
Employee --uses--> Laptop

Laptop --protected_by--> Endpoint Security

IT Support Team --manages--> IT Support Tickets
```

The knowledge graph can be generated by running:

```bash
python ontology.py
```

This creates an RDF Turtle file containing the graph.

---

## Testing

Run the automated test suite:

```bash
python -m pytest tests -v
```

Run routing evaluation:

```bash
python evaluate.py
```

The evaluation script compares the predicted route against the expected route in the golden dataset.

Routing accuracy is calculated only on the supplied evaluation examples. It is not a measure of overall answer quality or production performance.

---

## Current Limitations

- Initial routing uses keyword and ticket-ID matching.
- The system does not yet use an LLM for autonomous reasoning.
- Ticket information is stored in sample in-memory records.
- The policy knowledge base uses local sample documents.
- The RDF knowledge graph is a basic RDF model, not a formal OWL ontology.
- Evaluation focuses on routing accuracy rather than end-to-end answer quality.
- Authentication, authorisation, and production ticketing integrations are not implemented.

---

## Future Improvements

- Integrate an LLM for contextual question understanding.
- Introduce autonomous tool selection.
- Add human approval for sensitive IT actions.
- Connect to a real enterprise ticket management system.
- Improve retrieval evaluation using precision, recall, and relevance metrics.
- Expand the RDF model and introduce formal ontology constraints.
- Add structured logging and monitoring.

---

## Author

**Piyusha Mahesh Satam**

M.Sc. Data Science and Big Data Analytics

Interested in Data Science, AI, Machine Learning, and practical enterprise AI applications.

---

## Disclaimer

This project is an educational prototype developed to demonstrate RAG, workflow orchestration, MCP integration, and knowledge graph concepts. It is not intended to replace a production enterprise IT service management system.
