from __future__ import annotations

from typing import List, Optional, Protocol
from uuid import UUID

from ..models import Dispute


class DisputeRepository(Protocol):
    def add(self, dispute: Dispute) -> Dispute: ...

    def get(self, dispute_id: UUID) -> Optional[Dispute]: ...

    def update(self, dispute: Dispute) -> Dispute: ...

    def list(
        self,
        importer_id: Optional[str] = None,
        officer_id: Optional[str] = None,
    ) -> List[Dispute]: ...

    def delete(self, dispute_id: UUID) -> None: ...
