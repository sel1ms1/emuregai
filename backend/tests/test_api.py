from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, base_url="http://localhost:8000")


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_rejects_nonlocal_host_and_origin():
    assert client.get("/api/health", headers={"Host": "attacker.example:8000"}).status_code == 403
    assert client.get("/api/health", headers={"Host": "attacker@localhost:8000"}).status_code == 403
    assert client.get("/api/health", headers={"Host": "localhost:9000"}).status_code == 403
    assert client.get("/api/health", headers={"Origin": "https://attacker.example"}).status_code == 403
    assert client.get("/api/health", headers={"Origin": "http://localhost:5173/path"}).status_code == 403


def test_allows_documented_local_origins():
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200


def test_status_reads_knowledge_base():
    response = client.get("/api/status")
    assert response.status_code == 200
    body = response.json()
    # Ollama may be offline in CI; the copied knowledge base must still load.
    assert body["index_ready"] is True
    assert body["passages"] > 0
    assert body["embedding_windows"] > 0


def test_openapi_documents_endpoints():
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/api/health", "/api/status"} <= set(paths)


def test_openapi_lists_prototype_status_codes():
    responses = client.get("/openapi.json").json()["paths"]["/api/ask"]["post"]["responses"]
    assert {"200", "400", "413", "415", "429", "503"} <= set(responses)
    assert "422" not in responses


# The cases below are rejected before any model call, so Ollama is not needed.
def test_ask_rejects_non_json_with_415():
    response = client.post("/api/ask", content=b"question=hi", headers={"Content-Type": "text/plain"})
    assert response.status_code == 415


def test_ask_rejects_oversized_body_with_413():
    body = '{"question": "' + "x" * 64001 + '"}'
    response = client.post("/api/ask", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 413


def test_ask_rejects_invalid_fields_with_400():
    assert client.post("/api/ask", json={"profile": {}}).status_code == 400
    assert client.post("/api/ask", json={"question": ""}).status_code == 400


def test_ask_rejects_model_outside_server_allowlist():
    response = client.post("/api/ask", json={
        "question": "What are the registration rules?",
        "model": "unapproved-model:latest",
        "profile": {"programme": "undergraduate", "department": "Engineering"},
    })
    assert response.status_code == 400
    assert response.json() == {"message": "Choose an allowed model."}


def test_unknown_or_missing_citation_is_404():
    assert client.get("/api/citation", params={"unit_id": "missing"}).status_code == 404
    assert client.get("/api/citation").status_code == 404
