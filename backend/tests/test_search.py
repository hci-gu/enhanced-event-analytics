from concurrent.futures import ThreadPoolExecutor
from math import sqrt
from unittest.mock import Mock

import pytest

import app as backend
import search
from test_history import history_client, item
from vector_storage import VectorStorage


OWNER = "testuser0000001"
QUERY_VECTOR = [1.0] + [0.0] * 767


@pytest.fixture
def search_client(history_client, monkeypatch, tmp_path):
    with ThreadPoolExecutor(max_workers=1) as executor:
        storage = VectorStorage(tmp_path / "search-vectors")
        runtime = object()
        embed = Mock(return_value=QUERY_VECTOR)
        monkeypatch.setattr(search, "embed_query", embed)
        monkeypatch.setattr(backend.app.state, "embedding_runtime", runtime, raising=False)
        monkeypatch.setattr(backend.app.state, "embedding_executor", executor, raising=False)
        monkeypatch.setattr(backend.app.state, "vector_storage", storage, raising=False)
        yield (*history_client, storage, embed, runtime)
        storage.close()


def test_hybrid_search_ranks_both_signals_and_limits_results(search_client):
    client, state, requests, storage, embed, runtime = search_client
    title_match = item(1, title="ÖVERSVÄMNING")
    hybrid_match = item(2, title="Översvämning i staden")
    semantic_matches = [item(index, title="Vattenmassor i centrum") for index in range(3, 9)]
    weak_match = item(9, title="Soligt i hela landet")
    foreign_match = item(10, title="Vatten stiger")
    state["items"] = [weak_match, title_match, hybrid_match, *semantic_matches, foreign_match]

    storage.upsert(QUERY_VECTOR, OWNER, hybrid_match["analysis_id"])
    for record in semantic_matches:
        storage.upsert([0.75, 0.66] + [0.0] * 766, OWNER, record["analysis_id"])
    storage.upsert([0.0, 1.0] + [0.0] * 766, OWNER, weak_match["analysis_id"])
    storage.upsert(QUERY_VECTOR, "testuser0000002", foreign_match["analysis_id"])
    storage.upsert(QUERY_VECTOR, OWNER, item(11)["analysis_id"])

    response = client.post("/analyses/search", json={"query": "  översvämning  "})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json()["items"] == [hybrid_match, title_match, *semantic_matches[-1:-4:-1]]
    embed.assert_called_once_with("översvämning", runtime)
    assert requests[0].headers["Authorization"] == "user-token"
    assert requests[0].url.params["filter"] == f'created_by = "{OWNER}" && status = "Complete"'
    assert "original_text" not in requests[0].url.params["fields"]
    response = client.post("/analyses/search", json={"query": "översvämning", "limit": 25})
    assert response.status_code == 200
    assert response.json()["items"] == [hybrid_match, title_match, *reversed(semantic_matches)]


def test_lexical_search_reads_later_pages(search_client, monkeypatch):
    client, state, requests, _, _, _ = search_client
    monkeypatch.setattr(search, "TITLE_PAGE_SIZE", 1)
    record = item(1, title="Träd i Stormen")
    original = search.read_records

    def records_for_page(request, user, params):
        state["items"] = [item(0)] if "id >" not in params["filter"] else (
            [record] if item(0)["id"] in params["filter"] else []
        )
        return original(request, user, params)

    monkeypatch.setattr(search, "read_records", records_for_page)
    response = client.post("/analyses/search", json={"query": "stormen"})
    assert response.json()["items"] == [record]
    assert len(requests) == 3


def test_empty_search_and_embedding_failure_have_distinct_responses(search_client):
    client, state, _, storage, embed, _ = search_client
    record = item(title="Stort strömavbrott")
    state["items"] = [record]
    similarity = 0.60  # This vector passed the previous 0.50 cutoff.
    storage.upsert([similarity, sqrt(1 - similarity**2)] + [0.0] * 766, OWNER, record["analysis_id"])
    response = client.post("/analyses/search", json={"query": "asdfghjkl"})
    assert response.status_code == 200
    assert response.json() == {"items": []}
    assert client.post("/analyses/search", json={"query": "strömavbrott"}).json()["items"] == [record]
    embed.side_effect = RuntimeError("internal detail")
    response = client.post("/analyses/search", json={"query": "vulkan"})
    assert response.status_code == 503
    assert "internal detail" not in response.text


@pytest.mark.parametrize("query", [" \t ", "x" * 257])
def test_invalid_query_does_not_read_storage(search_client, query):
    client, _, requests, _, embed, _ = search_client
    assert client.post("/analyses/search", json={"query": query}).status_code == 422
    assert not requests
    embed.assert_not_called()


@pytest.mark.parametrize("limit", [0, 26, 5.5, True])
def test_invalid_search_limit_does_not_read_storage(search_client, limit):
    client, _, requests, _, embed, _ = search_client
    assert client.post("/analyses/search", json={"query": "storm", "limit": limit}).status_code == 422
    assert not requests
    embed.assert_not_called()


def test_search_requires_authentication(search_client, monkeypatch):
    client, _, requests, _, embed, _ = search_client
    monkeypatch.delitem(backend.app.dependency_overrides, backend.require_user)
    assert client.post("/analyses/search", json={"query": "storm"}).status_code == 401
    assert not requests
    embed.assert_not_called()
