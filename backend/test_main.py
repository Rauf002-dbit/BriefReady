from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_health():
    res = client.get("/")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_rejects_empty_or_whitespace():
    assert client.post("/analyze", json={"text": ""}).status_code == 422
    assert client.post("/analyze", json={"text": "   \n  "}).status_code == 422


def test_analyze_vague_request():
    res = client.post(
        "/analyze",
        json={"text": "Build a modern e-commerce website with payment functionality as soon as possible."},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["original"] == "Build a modern e-commerce website with payment functionality as soon as possible."
    assert any(f["status"] == "Confirmed" and f["evidence"] for f in data["findings"])
    assert any(f["status"] == "Unclear" and f["evidence"] for f in data["findings"])
    assert any(f["status"] == "Missing" and f["evidence"] is None for f in data["findings"])
    assert len(data["questions"]) > 0
    assert "completeness" in data
    assert "brief" in data
    assert "checklist" in data
