from __future__ import annotations

from decimal import Decimal
from uuid import UUID, uuid4

from ..enums import DisputeStatus, OutcomeEnum
from ..exceptions import InvalidTransition, NotFound, ValidationError
from ..models import Decision
from ..repo.base import DisputeRepository
from .workflow import DisputeWorkflow


class DecisionService:
    def __init__(self, repo: DisputeRepository, workflow: DisputeWorkflow) -> None:
        self._repo = repo
        self._workflow = workflow

    def record(
        self,
        dispute_id: UUID,
        outcome: OutcomeEnum,
        reasoning_text: str,
        decided_by: str,
        relief_amount: Decimal = Decimal("0.00"),
        actor: str | None = None,
    ) -> Decision:
        dispute = self._repo.get(dispute_id)
        if dispute is None:
            raise NotFound(f"dispute {dispute_id} not found")
        if dispute.status != DisputeStatus.HEARING_SCHEDULED:
            raise InvalidTransition(
                "decisions can only be recorded after a hearing is scheduled"
            )
        self._validate_relief(outcome, relief_amount, dispute.disputed_amount)
        decision = Decision(
            id=uuid4(),
            dispute_id=dispute_id,
            outcome=outcome,
            relief_amount=relief_amount,
            reasoning_text=reasoning_text,
            decided_by=decided_by,
        )
        dispute.decisions.append(decision)
        self._repo.update(dispute)
        self._workflow.mark_decided(dispute_id, actor or decided_by)
        return decision

    @staticmethod
    def _validate_relief(
        outcome: OutcomeEnum,
        relief_amount: Decimal,
        disputed_amount: Decimal,
    ) -> None:
        if relief_amount < Decimal("0.00"):
            raise ValidationError("relief_amount cannot be negative")
        if outcome == OutcomeEnum.REJECTED and relief_amount != Decimal("0.00"):
            raise ValidationError("rejected outcome must have zero relief")
        if outcome == OutcomeEnum.UPHELD and relief_amount != disputed_amount:
            raise ValidationError(
                "upheld outcome relief_amount must equal disputed_amount"
            )
        if outcome == OutcomeEnum.PARTIALLY_UPHELD:
            if relief_amount <= Decimal("0.00") or relief_amount >= disputed_amount:
                raise ValidationError(
                    "partially-upheld relief must be between 0 and the disputed amount"
                )
        if outcome == OutcomeEnum.REMITTED and relief_amount != Decimal("0.00"):
            raise ValidationError("remitted outcome must have zero relief")
