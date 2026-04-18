from __future__ import annotations

import hashlib
from uuid import UUID, uuid4

from ..enums import DisputeStatus, EvidenceKind
from ..exceptions import DuplicateEvidence, InvalidTransition, NotFound
from ..models import Evidence
from ..repo.base import DisputeRepository


_ATTACH_ALLOWED = {
    DisputeStatus.FILED,
    DisputeStatus.UNDER_REVIEW,
    DisputeStatus.HEARING_SCHEDULED,
    DisputeStatus.APPEALED,
}


def compute_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


class EvidenceService:
    def __init__(self, repo: DisputeRepository) -> None:
        self._repo = repo

    def attach(
        self,
        dispute_id: UUID,
        kind: EvidenceKind,
        file_ref: str,
        content: str,
        description: str | None = None,
    ) -> Evidence:
        dispute = self._repo.get(dispute_id)
        if dispute is None:
            raise NotFound(f"dispute {dispute_id} not found")
        if dispute.status not in _ATTACH_ALLOWED:
            raise InvalidTransition(
                f"cannot attach evidence while dispute is {dispute.status.value}"
            )
        digest = compute_hash(content)
        if any(e.hash == digest for e in dispute.evidence):
            raise DuplicateEvidence("evidence with identical content already attached")
        ev = Evidence(
            id=uuid4(),
            dispute_id=dispute_id,
            kind=kind,
            file_ref=file_ref,
            hash=digest,
            description=description,
        )
        dispute.evidence.append(ev)
        self._repo.update(dispute)
        return ev

    def list_for(self, dispute_id: UUID) -> list[Evidence]:
        dispute = self._repo.get(dispute_id)
        if dispute is None:
            raise NotFound(f"dispute {dispute_id} not found")
        return list(dispute.evidence)
