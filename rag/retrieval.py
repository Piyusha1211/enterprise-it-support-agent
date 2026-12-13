from pathlib import Path
from typing import TypedDict

import chromadb

from chromadb.utils.embedding_functions import (
    SentenceTransformerEmbeddingFunction
)

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_FILE = BASE_DIR / "data" / "it_policies.txt"

embedding_function = SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)

client = chromadb.PersistentClient(
    path=str(BASE_DIR / "chroma_db")
)

collection = client.get_or_create_collection(
    name="company_it_policies",
    embedding_function=embedding_function
)


class RetrievedDocument(TypedDict):
    text: str
    source: str


def index_documents() -> None:
    """Load company policies into ChromaDB."""

    documents = DATA_FILE.read_text(
        encoding="utf-8"
    ).split("\n\n")

    documents = [
        document.strip()
        for document in documents
        if document.strip()
    ]

    collection.upsert(
        ids=[f"policy_{i}" for i in range(len(documents))],
        documents=documents,
        metadatas=[
            {"source": "it_policies.txt"}
            for _ in documents
        ]
    )


def retrieve_documents(
    query: str,
    top_k: int = 2
) -> list[RetrievedDocument]:
    """Retrieve relevant policy documents."""

    # Check whether the ChromaDB collection contains documents
    document_count = collection.count()

    if document_count == 0:
        return []

    # Prevent requesting more documents than are available
    top_k = min(top_k, document_count)

    # Search for relevant documents
    results = collection.query(
        query_texts=[query],
        n_results=top_k
    )

    documents = results["documents"][0]
    sources = results["ids"][0]

    return [
        {
            "text": document,
            "source": source
        }
        for document, source in zip(documents, sources)
    ]


if __name__ == "__main__":
    index_documents()

    results = retrieve_documents(
        "What should I do if my laptop is stolen?"
    )

    for result in results:
        print(result)