from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Dict, Set
from uuid import UUID, uuid4

from ..enums import DisputeStatus, GroundsEnum
from ..exceptions import InvalidTransition, NotFound, ValidationError
from ..models import AuditEntry, Dispute, FileDisputeRequest
from ..repo.base import DisputeRepository


_ALLOWED: Dict[DisputeStatus, Set[DisputeStatus]] = {
    DisputeStatus.FILED: {DisputeStatus.UNDER_REVIEW},
    DisputeStatus.UNDER_REVIEW: {DisputeStatus.HEARING_SCHEDULED},
    DisputeStatus.HEARING_SCHEDULED: {DisputeStatus.DECIDED},
    DisputeStatus.DECIDED: {DisputeStatus.APPEALED, DisputeStatus.CLOSED},
    DisputeStatus.APPEALED: {DisputeStatus.CLOSED},
    DisputeStatus.CLOSED: set(),
}


class DisputeWorkflow:
    """State machine that guards Dispute lifecycle transitions."""

    def __init__(self, repo: DisputeRepository) -> None:
        self._repo = repo

    @staticmethod
    def can_transition(current: DisputeStatus, target: DisputeStatus) -> bool:
        return target in _ALLOWED.get(current, set())

    def file_dispute(self, req: FileDisputeRequest, actor: str) -> Dispute:
        if req.filed_on > date.today():
            raise ValidationError("filed_on cannot be in the future")
        dispute = Dispute(
            id=uuid4(),
            declaration_ref=req.declaration_ref,
            importer_id=req.importer_id,
            filed_on=req.filed_on,
            grounds=GroundsEnum(req.grounds),
            disputed_amount=req.disputed_amount,
            status=DisputeStatus.FILED,
        )
        dispute.audit.append(
            AuditEntry(
                actor=actor,
                from_status=None,
                to_status=DisputeStatus.FILED,
                note="Dispute filed",
            )
        )
        return self._repo.add(dispute)

    def _load(self, dispute_id: UUID) -> Dispute:
        d = self._repo.get(dispute_id)
        if d is None:
            raise NotFound(f"dispute {dispute_id} not found")
        return d

    def _advance(
        self,
        dispute: Dispute,
        target: DisputeStatus,
        actor: str,
        note: str,
    ) -> Dispute:
        if not self.can_transition(dispute.status, target):
            raise InvalidTransition(
                f"cannot move from {dispute.status.value} to {target.value}"
            )
        from_status = dispute.status
        dispute.status = target
        dispute.audit.append(
            AuditEntry(
                actor=actor,
                from_status=from_status,
                to_status=target,
                note=note,
            )
        )
        return self._repo.update(dispute)

    def start_review(self, dispute_id: UUID, officer_id: str, actor: str) -> Dispute:
        dispute = self._load(dispute_id)
        dispute.assigned_officer_id = officer_id
        return self._advance(
            dispute,
            DisputeStatus.UNDER_REVIEW,
            actor,
            f"Assigned to officer {officer_id}",
        )

    def schedule_hearing(
        self,
        dispute_id: UUID,
        scheduled_for: datetime,
        officer_id: str,
        actor: str,
    ) -> Dispute:
        if scheduled_for <= datetime.now(timezone.utc):
            raise ValidationError("hearing must be scheduled in the future")
        dispute = self._load(dispute_id)
        dispute.assigned_officer_id = officer_id
        dispute.hearing_scheduled_for = scheduled_for
        return self._advance(
            dispute,
            DisputeStatus.HEARING_SCHEDULED,
            actor,
            f"Hearing scheduled for {scheduled_for.isoformat()}",
        )

    def mark_decided(self, dispute_id: UUID, actor: str) -> Dispute:
        dispute = self._load(dispute_id)
        return self._advance(dispute, DisputeStatus.DECIDED, actor, "Decision recorded")

    def appeal(self, dispute_id: UUID, reason: str, actor: str) -> Dispute:
        dispute = self._load(dispute_id)
        return self._advance(
            dispute,
            DisputeStatus.APPEALED,
            actor,
            f"Appeal lodged: {reason}",
        )

    def close(self, dispute_id: UUID, actor: str, note: str | None = None) -> Dispute:
        dispute = self._load(dispute_id)
        return self._advance(
            dispute,
            DisputeStatus.CLOSED,
            actor,
            note or "Dispute closed",
        )
