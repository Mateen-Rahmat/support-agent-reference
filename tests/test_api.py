from fastapi.testclient import TestClient

from support_agent.api import create_app


def test_chat_flow_and_trace(agent):
    client = TestClient(create_app(agent))
    assert client.get("/healthz").json() == {"ok": True, "provider": "mock"}
    assert len(client.get("/api/customers").json()) == 3

    r = client.post(
        "/api/chat", json={"customer": "ana@example.com", "message": "refund ORD-10001"}
    ).json()
    cid = r["conversation_id"]
    assert r["outcome"] == "awaiting_confirmation"
    r = client.post(
        "/api/chat", json={"customer": "ana@example.com", "message": "yes", "conversation_id": cid}
    ).json()
    assert r["outcome"] == "refund_issued"
    trace = client.get(f"/api/traces/{cid}").json()
    assert len(trace["turns"]) == 2


def test_rejects_unknown_customer_and_bad_ids(agent):
    client = TestClient(create_app(agent))
    assert client.post("/api/chat", json={"customer": "x@y.z", "message": "hi"}).status_code == 401
    bad = {"customer": "ana@example.com", "message": "hi", "conversation_id": "../../etc"}
    assert client.post("/api/chat", json=bad).status_code == 422
    assert client.get("/api/traces/..%2F..%2Fetc").status_code in (404, 422)
    assert client.get("/api/traces/does-not-exist").status_code == 404


def test_index_served(agent):
    assert TestClient(create_app(agent)).get("/").status_code == 200
