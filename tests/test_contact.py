import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.exceptions import EmailDeliveryError
from app.main import app
from app.schemas.contact import AIAnalysis

client = TestClient(app)

VALID_PAYLOAD = {
    "name": "John Doe",
    "phone": "+1 202-555-0134",
    "email": "john@example.com",
    "comment": "Interested in discussing a backend project.",
}

FAKE_ANALYSIS = AIAnalysis(sentiment="positive", category="collaboration", priority="high", ai_available=True)


@pytest.fixture(autouse=True)
def isolate_database(tmp_path, monkeypatch):
    import app.database as database
    import app.services.storage_service as storage

    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False}
    )
    database.Base.metadata.create_all(bind=test_engine)
    TestSessionLocal = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)

    monkeypatch.setattr(storage, "SessionLocal", TestSessionLocal)
    yield


def test_contact_invalid_email_returns_422():
    payload = {**VALID_PAYLOAD, "email": "not-an-email"}
    response = client.post("/api/contact", json=payload)
    assert response.status_code == 422


def test_contact_invalid_phone_returns_422():
    payload = {**VALID_PAYLOAD, "phone": "abc"}
    response = client.post("/api/contact", json=payload)
    assert response.status_code == 422


def test_contact_comment_too_short_returns_422():
    payload = {**VALID_PAYLOAD, "comment": "hi"}
    response = client.post("/api/contact", json=payload)
    assert response.status_code == 422


def test_contact_success(monkeypatch):
    import app.api.contact as contact_api

    async def fake_analyze(comment):
        return FAKE_ANALYSIS

    async def fake_send(data, analysis):
        return None

    monkeypatch.setattr(contact_api, "analyze_comment", fake_analyze)
    monkeypatch.setattr(contact_api, "send_contact_notifications", fake_send)

    response = client.post("/api/contact", json=VALID_PAYLOAD)

    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert body["analysis"]["sentiment"] == "positive"
    assert body["analysis"]["category"] == "collaboration"


def test_contact_email_failure_returns_502_but_is_recorded(monkeypatch):
    import app.api.contact as contact_api
    import app.services.storage_service as storage
    from app.database.models import ContactSubmission

    async def fake_analyze(comment):
        return FAKE_ANALYSIS

    async def fake_send_failing(data, analysis):
        raise EmailDeliveryError("SMTP down")

    monkeypatch.setattr(contact_api, "analyze_comment", fake_analyze)
    monkeypatch.setattr(contact_api, "send_contact_notifications", fake_send_failing)

    response = client.post("/api/contact", json=VALID_PAYLOAD)

    assert response.status_code == 502

    with storage.SessionLocal() as session:
        rows = session.query(ContactSubmission).all()

    assert len(rows) == 1
    assert rows[0].email_sent is False


def test_health_endpoint():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_metrics_endpoint_returns_defaults_when_empty():
    response = client.get("/api/metrics")
    assert response.status_code == 200
    assert response.json() == {
        "total_requests": 0,
        "successful": 0,
        "email_failures": 0,
        "by_sentiment": {},
        "by_category": {},
        "ai_available_count": 0,
    }


def test_metrics_aggregates_after_submission(monkeypatch):
    import app.api.contact as contact_api

    async def fake_analyze(comment):
        return FAKE_ANALYSIS

    async def fake_send(data, analysis):
        return None

    monkeypatch.setattr(contact_api, "analyze_comment", fake_analyze)
    monkeypatch.setattr(contact_api, "send_contact_notifications", fake_send)

    client.post("/api/contact", json=VALID_PAYLOAD)

    response = client.get("/api/metrics")
    body = response.json()
    assert body["total_requests"] == 1
    assert body["successful"] == 1
    assert body["by_sentiment"] == {"positive": 1}
    assert body["by_category"] == {"collaboration": 1}
    assert body["ai_available_count"] == 1
