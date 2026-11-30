from fastapi.testclient import TestClient

from app.agent.orchestrator import Orchestrator
from app.main import app
from app.rag.models import RAGDocument
from app.rag.qdrant_store import QdrantStore


def test_state_pack_is_listed_with_citations_and_distinct_coverage():
    client = TestClient(app)
    stats = client.get("/api/v1/knowledge/stats").json()
    assert stats["total_documents"] == 62
    assert len(stats["state_coverage"]) == 12
    assert sum(stats["state_coverage"].values()) == 26

    delhi = client.get("/api/v1/knowledge/states/delhi").json()
    assert delhi["state"] == "Delhi"
    assert delhi["total"] == 3
    assert all(item["state"] == "Delhi" and item["jurisdiction"] == "ut" for item in delhi["items"])
    assert all(item["url"].startswith("https://labour.delhi.gov.in/") for item in delhi["items"])
    assert client.get("/api/v1/knowledge/states/Assam").json()["total"] == 0
    assert client.get("/api/v1/knowledge/states/Atlantis").status_code == 404
    bihar_sources = client.get("/api/v1/knowledge/sources", params={"state": "Bihar"}).json()
    assert any(source["id"] == "STATE-BH-GIG-ACT" for source in bihar_sources["sources"])
    assert all("Act, 2024" not in source["title"] for source in bihar_sources["sources"])


def test_retrieval_keeps_only_matching_state_or_ut_records():
    retriever = Orchestrator()._get_retriever()
    for state, prefix in [("Maharashtra", "STATE-MH"), ("Delhi", "STATE-DL"), ("Bihar", "STATE-BH")]:
        evidence = retriever.retrieve(
            query="unpaid wages minimum wage orders deductions pay complaint",
            state=state,
            issue="unpaid_wages",
        )
        assert evidence.state == state
        assert any(finding.source_id.startswith(prefix) for finding in evidence.evidence)
        assert all(finding.state in {"", state} for finding in evidence.evidence)

    unknown_state = retriever.retrieve(query="minimum wage", issue="unpaid_wages")
    assert all(finding.jurisdiction == "central" for finding in unknown_state.evidence)


def test_vector_filter_includes_central_and_selected_ut():
    store = QdrantStore()
    store.create_collection(2)
    docs = [
        RAGDocument(
            doc_id=source, text="wage claim", source_id=source, title=source,
            authority="fixture", jurisdiction=jurisdiction, state=state,
        )
        for source, jurisdiction, state in [
            ("central", "central", ""),
            ("delhi", "ut", "Delhi"),
            ("bihar", "state", "Bihar"),
        ]
    ]
    store.upsert_documents(docs, [[1.0, 0.0]] * 3)
    results = store.search([1.0, 0.0], jurisdiction="central", state="Delhi")
    assert {result["payload"]["source_id"] for result in results} == {"central", "delhi"}
