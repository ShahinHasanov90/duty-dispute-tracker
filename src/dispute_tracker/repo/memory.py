from __future__ import annotations

from copy import deepcopy
from threading import RLock
from typing import Dict, List, Optional
from uuid import UUID

from ..exceptions import NotFound
from ..models import Dispute


class InMemoryDisputeRepository:
    """Thread-safe in-memory repository used for tests and the portfolio demo."""

    def __init__(self) -> None:
        self._store: Dict[UUID, Dispute] = {}
        self._lock = RLock()

    def add(self, dispute: Dispute) -> Dispute:
        with self._lock:
            self._store[dispute.id] = deepcopy(dispute)
            return deepcopy(dispute)

    def get(self, dispute_id: UUID) -> Optional[Dispute]:
        with self._lock:
            found = self._store.get(dispute_id)
            return deepcopy(found) if found is not None else None

    def update(self, dispute: Dispute) -> Dispute:
        with self._lock:
            if dispute.id not in self._store:
                raise NotFound(f"dispute {dispute.id} not found")
            self._store[dispute.id] = deepcopy(dispute)
            return deepcopy(dispute)

    def list(
        self,
        importer_id: Optional[str] = None,
        officer_id: Optional[str] = None,
    ) -> List[Dispute]:
        with self._lock:
            results = []
            for d in self._store.values():
                if importer_id is not None and d.importer_id != importer_id:
                    continue
                if officer_id is not None and d.assigned_officer_id != officer_id:
                    continue
                results.append(deepcopy(d))
            results.sort(key=lambda x: x.filed_on, reverse=True)
            return results

    def delete(self, dispute_id: UUID) -> None:
        with self._lock:
            if dispute_id not in self._store:
                raise NotFound(f"dispute {dispute_id} not found")
            del self._store[dispute_id]

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
