from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from dispute_tracker.enums import DisputeStatus, EvidenceKind, GroundsEnum
from dispute_tracker.exceptions import DuplicateEvidence, InvalidTransition, NotFound
from dispute_tracker.models import FileDisputeRequest
from dispute_tracker.repo.memory import InMemoryDisputeRepository
from dispute_tracker.services.evidence import EvidenceService, compute_hash
from dispute_tracker.services.workflow import DisputeWorkflow


def _make_env():
    repo = InMemoryDisputeRepository()
    wf = DisputeWorkflow(repo)
    ev = EvidenceService(repo)
    req = FileDisputeRequest(
        declaration_ref="DCL-2026-7",
        importer_id="IMP-7",
        filed_on=date.today(),
        grounds=GroundsEnum.INCORRECT_CLASSIFICATION,
        disputed_amount=Decimal("900.50"),
    )
    dispute = wf.file_dispute(req, actor="user:imp")
    return repo, wf, ev, dispute


def test_hash_is_sha256_hex():
    h = compute_hash("hello world")
    assert len(h) == 64
    assert all(c in "0123456789abcdef" for c in h)


def test_attach_evidence_persists_and_hashes():
    repo, _wf, ev, dispute = _make_env()
    result = ev.attach(
        dispute.id,
        EvidenceKind.INVOICE,
        "s3://bucket/invoice.pdf",
        content="invoice-body",
        description="Commercial invoice",
    )
    assert result.hash == compute_hash("invoice-body")
    stored = repo.get(dispute.id)
    assert len(stored.evidence) == 1
    assert stored.evidence[0].kind == EvidenceKind.INVOICE


def test_duplicate_content_is_rejected():
    _repo, _wf, ev, dispute = _make_env()
    ev.attach(dispute.id, EvidenceKind.INVOICE, "a.pdf", content="payload")
    with pytest.raises(DuplicateEvidence):
        ev.attach(dispute.id, EvidenceKind.INVOICE, "b.pdf", content="payload")


def test_cannot_attach_when_closed():
    repo, wf, ev, dispute = _make_env()
    wf.start_review(dispute.id, "OFF-1", actor="user:off")
    future = datetime.now(timezone.utc) + timedelta(days=1)
    wf.schedule_hearing(dispute.id, future, "OFF-1", actor="user:off")
    wf.mark_decided(dispute.id, actor="user:off")
    wf.close(dispute.id, actor="user:off")
    assert repo.get(dispute.id).status == DisputeStatus.CLOSED
    with pytest.raises(InvalidTransition):
        ev.attach(dispute.id, EvidenceKind.CORRESPONDENCE, "x.pdf", content="z")


def test_attach_unknown_dispute_raises_not_found():
    from uuid import uuid4

    repo = InMemoryDisputeRepository()
    ev = EvidenceService(repo)
    with pytest.raises(NotFound):
        ev.attach(uuid4(), EvidenceKind.INVOICE, "x.pdf", content="y")
