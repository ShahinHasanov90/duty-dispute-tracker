from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from dispute_tracker.enums import DisputeStatus, GroundsEnum
from dispute_tracker.exceptions import InvalidTransition, NotFound, ValidationError
from dispute_tracker.models import FileDisputeRequest
from dispute_tracker.repo.memory import InMemoryDisputeRepository
from dispute_tracker.services.workflow import DisputeWorkflow


def _make_request(**overrides) -> FileDisputeRequest:
    defaults = dict(
        declaration_ref="DCL-2026-0001",
        importer_id="IMP-001",
        filed_on=date.today(),
        grounds=GroundsEnum.INCORRECT_VALUATION,
        disputed_amount=Decimal("1200.00"),
    )
    defaults.update(overrides)
    return FileDisputeRequest(**defaults)


def _make_env():
    repo = InMemoryDisputeRepository()
    return repo, DisputeWorkflow(repo)


def test_file_dispute_starts_in_filed_state_with_audit_entry():
    _repo, wf = _make_env()
    dispute = wf.file_dispute(_make_request(), actor="user:importer")
    assert dispute.status == DisputeStatus.FILED
    assert len(dispute.audit) == 1
    assert dispute.audit[0].to_status == DisputeStatus.FILED
    assert dispute.audit[0].from_status is None


def test_happy_path_transitions_through_full_lifecycle():
    _repo, wf = _make_env()
    dispute = wf.file_dispute(_make_request(), actor="user:imp")
    dispute = wf.start_review(dispute.id, officer_id="OFF-1", actor="user:off")
    assert dispute.status == DisputeStatus.UNDER_REVIEW
    future = datetime.now(timezone.utc) + timedelta(days=5)
    dispute = wf.schedule_hearing(dispute.id, future, "OFF-1", actor="user:off")
    assert dispute.status == DisputeStatus.HEARING_SCHEDULED
    dispute = wf.mark_decided(dispute.id, actor="user:off")
    assert dispute.status == DisputeStatus.DECIDED
    dispute = wf.close(dispute.id, actor="user:off")
    assert dispute.status == DisputeStatus.CLOSED
    assert [a.to_status for a in dispute.audit] == [
        DisputeStatus.FILED,
        DisputeStatus.UNDER_REVIEW,
        DisputeStatus.HEARING_SCHEDULED,
        DisputeStatus.DECIDED,
        DisputeStatus.CLOSED,
    ]


def test_cannot_skip_states():
    _repo, wf = _make_env()
    dispute = wf.file_dispute(_make_request(), actor="user:imp")
    with pytest.raises(InvalidTransition):
        wf.mark_decided(dispute.id, actor="user:x")


def test_cannot_transition_from_closed():
    _repo, wf = _make_env()
    dispute = wf.file_dispute(_make_request(), actor="user:imp")
    dispute = wf.start_review(dispute.id, "OFF-1", actor="user:off")
    future = datetime.now(timezone.utc) + timedelta(days=1)
    dispute = wf.schedule_hearing(dispute.id, future, "OFF-1", actor="user:off")
    dispute = wf.mark_decided(dispute.id, actor="user:off")
    dispute = wf.close(dispute.id, actor="user:off")
    with pytest.raises(InvalidTransition):
        wf.appeal(dispute.id, reason="retry", actor="user:imp")


def test_appeal_branch_from_decided_then_close():
    _repo, wf = _make_env()
    dispute = wf.file_dispute(_make_request(), actor="user:imp")
    dispute = wf.start_review(dispute.id, "OFF-1", actor="user:off")
    future = datetime.now(timezone.utc) + timedelta(days=2)
    dispute = wf.schedule_hearing(dispute.id, future, "OFF-1", actor="user:off")
    dispute = wf.mark_decided(dispute.id, actor="user:off")
    dispute = wf.appeal(dispute.id, reason="new evidence", actor="user:imp")
    assert dispute.status == DisputeStatus.APPEALED
    dispute = wf.close(dispute.id, actor="user:off", note="resolved post-appeal")
    assert dispute.status == DisputeStatus.CLOSED


def test_file_dispute_rejects_future_filed_on():
    _repo, wf = _make_env()
    future_req = _make_request(filed_on=date.today() + timedelta(days=1))
    with pytest.raises(ValidationError):
        wf.file_dispute(future_req, actor="user:imp")


def test_schedule_hearing_must_be_in_future():
    _repo, wf = _make_env()
    dispute = wf.file_dispute(_make_request(), actor="user:imp")
    dispute = wf.start_review(dispute.id, "OFF-1", actor="user:off")
    past = datetime.now(timezone.utc) - timedelta(days=1)
    with pytest.raises(ValidationError):
        wf.schedule_hearing(dispute.id, past, "OFF-1", actor="user:off")


def test_load_missing_dispute_raises_not_found():
    from uuid import uuid4

    _repo, wf = _make_env()
    with pytest.raises(NotFound):
        wf.start_review(uuid4(), "OFF-1", actor="user:off")


def test_can_transition_truth_table():
    assert DisputeWorkflow.can_transition(DisputeStatus.FILED, DisputeStatus.UNDER_REVIEW)
    assert DisputeWorkflow.can_transition(
        DisputeStatus.DECIDED, DisputeStatus.APPEALED
    )
    assert not DisputeWorkflow.can_transition(
        DisputeStatus.FILED, DisputeStatus.CLOSED
    )
    assert not DisputeWorkflow.can_transition(
        DisputeStatus.CLOSED, DisputeStatus.APPEALED
    )
