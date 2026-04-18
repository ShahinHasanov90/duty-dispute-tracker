from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from dispute_tracker.enums import DisputeStatus, GroundsEnum, OutcomeEnum
from dispute_tracker.exceptions import InvalidTransition, ValidationError
from dispute_tracker.models import FileDisputeRequest
from dispute_tracker.repo.memory import InMemoryDisputeRepository
from dispute_tracker.services.decisions import DecisionService
from dispute_tracker.services.workflow import DisputeWorkflow


def _make_env_at_hearing(amount: Decimal = Decimal("1000.00")):
    repo = InMemoryDisputeRepository()
    wf = DisputeWorkflow(repo)
    ds = DecisionService(repo, wf)
    req = FileDisputeRequest(
        declaration_ref="DCL-DEC-1",
        importer_id="IMP-DEC",
        filed_on=date.today(),
        grounds=GroundsEnum.ORIGIN_CHALLENGE,
        disputed_amount=amount,
    )
    dispute = wf.file_dispute(req, actor="user:imp")
    wf.start_review(dispute.id, "OFF-1", actor="user:off")
    wf.schedule_hearing(
        dispute.id,
        datetime.now(timezone.utc) + timedelta(days=3),
        "OFF-1",
        actor="user:off",
    )
    return repo, wf, ds, dispute


def test_upheld_decision_requires_full_relief_amount():
    _repo, _wf, ds, dispute = _make_env_at_hearing(Decimal("1000.00"))
    result = ds.record(
        dispute_id=dispute.id,
        outcome=OutcomeEnum.UPHELD,
        reasoning_text="Classification argument prevails on merit.",
        decided_by="officer@agency",
        relief_amount=Decimal("1000.00"),
    )
    assert result.outcome == OutcomeEnum.UPHELD
    assert result.relief_amount == Decimal("1000.00")


def test_upheld_with_wrong_relief_raises_validation():
    _repo, _wf, ds, dispute = _make_env_at_hearing(Decimal("1000.00"))
    with pytest.raises(ValidationError):
        ds.record(
            dispute_id=dispute.id,
            outcome=OutcomeEnum.UPHELD,
            reasoning_text="Attempt with partial relief on upheld outcome.",
            decided_by="off",
            relief_amount=Decimal("500.00"),
        )


def test_partially_upheld_must_be_between_zero_and_disputed():
    _repo, _wf, ds, dispute = _make_env_at_hearing(Decimal("800.00"))
    result = ds.record(
        dispute_id=dispute.id,
        outcome=OutcomeEnum.PARTIALLY_UPHELD,
        reasoning_text="Valuation adjustment partially accepted by officer.",
        decided_by="off",
        relief_amount=Decimal("350.00"),
    )
    assert result.outcome == OutcomeEnum.PARTIALLY_UPHELD


def test_partially_upheld_equal_to_disputed_is_rejected():
    _repo, _wf, ds, dispute = _make_env_at_hearing(Decimal("800.00"))
    with pytest.raises(ValidationError):
        ds.record(
            dispute_id=dispute.id,
            outcome=OutcomeEnum.PARTIALLY_UPHELD,
            reasoning_text="Claim equal to disputed amount under partially-upheld.",
            decided_by="off",
            relief_amount=Decimal("800.00"),
        )


def test_rejected_must_have_zero_relief():
    _repo, _wf, ds, dispute = _make_env_at_hearing()
    with pytest.raises(ValidationError):
        ds.record(
            dispute_id=dispute.id,
            outcome=OutcomeEnum.REJECTED,
            reasoning_text="Rejected claim with non-zero relief.",
            decided_by="off",
            relief_amount=Decimal("1.00"),
        )


def test_recording_decision_advances_status_to_decided():
    repo, _wf, ds, dispute = _make_env_at_hearing()
    ds.record(
        dispute_id=dispute.id,
        outcome=OutcomeEnum.REJECTED,
        reasoning_text="Grounds insufficient under the applicable rules.",
        decided_by="officer@agency",
        relief_amount=Decimal("0.00"),
    )
    refreshed = repo.get(dispute.id)
    assert refreshed.status == DisputeStatus.DECIDED
    assert len(refreshed.decisions) == 1


def test_cannot_record_decision_before_hearing():
    repo = InMemoryDisputeRepository()
    wf = DisputeWorkflow(repo)
    ds = DecisionService(repo, wf)
    req = FileDisputeRequest(
        declaration_ref="DCL-X",
        importer_id="IMP-X",
        filed_on=date.today(),
        grounds=GroundsEnum.OTHER,
        disputed_amount=Decimal("200.00"),
    )
    dispute = wf.file_dispute(req, actor="user:imp")
    with pytest.raises(InvalidTransition):
        ds.record(
            dispute_id=dispute.id,
            outcome=OutcomeEnum.REJECTED,
            reasoning_text="Early decision attempt before hearing.",
            decided_by="off",
            relief_amount=Decimal("0.00"),
        )
