from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from dispute_tracker.api.deps import get_repo, reset_repo_for_tests
from dispute_tracker.main import create_app


@pytest.fixture()
def client() -> TestClient:
    reset_repo_for_tests()
    get_repo()
    app = create_app()
    return TestClient(app)


def _importer_headers(actor_id: str = "IMP-ALPHA") -> dict[str, str]:
    return {"X-Actor": actor_id, "X-Role": "Importer"}


def _officer_headers(actor_id: str = "OFF-1") -> dict[str, str]:
    return {"X-Actor": actor_id, "X-Role": "Officer"}


def _manager_headers(actor_id: str = "MGR-1") -> dict[str, str]:
    return {"X-Actor": actor_id, "X-Role": "Manager"}


def _file_payload(ref: str = "DCL-API-1") -> dict:
    return {
        "declaration_ref": ref,
        "importer_id": "IMP-ALPHA",
        "filed_on": date.today().isoformat(),
        "grounds": "IncorrectValuation",
        "disputed_amount": "500.00",
    }


def test_healthcheck_returns_ok(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_requires_auth_headers(client: TestClient):
    resp = client.post("/disputes", json=_file_payload())
    assert resp.status_code == 401


def test_importer_files_dispute_and_lists_only_own(client: TestClient):
    r1 = client.post("/disputes", json=_file_payload("A"), headers=_importer_headers())
    assert r1.status_code == 201
    r2 = client.post(
        "/disputes",
        json={**_file_payload("B"), "importer_id": "IMP-BETA"},
        headers={"X-Actor": "IMP-BETA", "X-Role": "Importer"},
    )
    assert r2.status_code == 201
    resp = client.get("/disputes", headers=_importer_headers("IMP-ALPHA"))
    assert resp.status_code == 200
    data = resp.json()
    assert all(d["importer_id"] == "IMP-ALPHA" for d in data)
    assert len(data) == 1


def test_officer_cannot_file_dispute(client: TestClient):
    resp = client.post("/disputes", json=_file_payload(), headers=_officer_headers())
    assert resp.status_code == 403


def test_full_lifecycle_and_export(client: TestClient):
    created = client.post(
        "/disputes", json=_file_payload("FULL"), headers=_importer_headers()
    ).json()
    dispute_id = created["id"]

    ev = client.post(
        f"/disputes/{dispute_id}/evidence",
        json={
            "kind": "Invoice",
            "file_ref": "s3://ev/invoice.pdf",
            "content": "invoice-content",
            "description": "commercial invoice",
        },
        headers=_importer_headers(),
    )
    assert ev.status_code == 200

    review = client.post(
        f"/disputes/{dispute_id}/start-review?officer_id=OFF-1",
        headers=_officer_headers(),
    )
    assert review.status_code == 200
    assert review.json()["status"] == "UnderReview"

    future = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    hearing = client.post(
        f"/disputes/{dispute_id}/hearing",
        json={"scheduled_for": future, "officer_id": "OFF-1"},
        headers=_officer_headers(),
    )
    assert hearing.status_code == 200
    assert hearing.json()["status"] == "HearingScheduled"

    decision = client.post(
        f"/disputes/{dispute_id}/decision",
        json={
            "outcome": "PartiallyUpheld",
            "relief_amount": "250.00",
            "reasoning_text": "Valuation partly accepted.",
            "decided_by": "officer@agency",
        },
        headers=_officer_headers(),
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == "Decided"

    export = client.get(
        f"/disputes/{dispute_id}/export", headers=_manager_headers()
    )
    assert export.status_code == 200
    body = export.text
    assert "DUTY DISPUTE BINDING-DECISION EXPORT PACKAGE" in body
    assert "PartiallyUpheld" in body
    assert "Invoice" in body


def test_export_blocked_before_decision(client: TestClient):
    created = client.post(
        "/disputes", json=_file_payload("NODEC"), headers=_importer_headers()
    ).json()
    resp = client.get(
        f"/disputes/{created['id']}/export", headers=_officer_headers()
    )
    assert resp.status_code == 422


def test_invalid_transition_returns_conflict(client: TestClient):
    created = client.post(
        "/disputes", json=_file_payload("BADTR"), headers=_importer_headers()
    ).json()
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    resp = client.post(
        f"/disputes/{created['id']}/hearing",
        json={"scheduled_for": future, "officer_id": "OFF-2"},
        headers=_officer_headers(),
    )
    assert resp.status_code == 409
