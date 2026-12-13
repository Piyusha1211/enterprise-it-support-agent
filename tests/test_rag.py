
from rag.retrieval import index_documents, retrieve_documents


def test_policy_indexing():
    """Verify that IT policies can be indexed."""

    index_documents()

    results = retrieve_documents(
        "company IT security policy",
        top_k=2
    )

    assert isinstance(results, list)
    assert len(results) > 0


def test_document_retrieval():
    """Verify that relevant policy documents are returned."""

    index_documents()

    results = retrieve_documents(
        "lost company laptop security",
        top_k=2
    )

    assert isinstance(results, list)

    for document in results:
        assert "text" in document
        assert "source" in document
        assert isinstance(document["text"], str)
        assert isinstance(document["source"], str)
        assert document["text"].strip() != ""
