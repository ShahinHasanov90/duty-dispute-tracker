from __future__ import annotations

from functools import lru_cache

from fastapi import Header, HTTPException, status

from ..enums import Role
from ..repo.memory import InMemoryDisputeRepository
from ..services.decisions import DecisionService
from ..services.evidence import EvidenceService
from ..services.export import ExportService
from ..services.workflow import DisputeWorkflow
from .roles import Actor


@lru_cache(maxsize=1)
def get_repo() -> InMemoryDisputeRepository:
    return InMemoryDisputeRepository()


def get_workflow() -> DisputeWorkflow:
    return DisputeWorkflow(get_repo())


def get_evidence_service() -> EvidenceService:
    return EvidenceService(get_repo())


def get_decision_service() -> DecisionService:
    return DecisionService(get_repo(), get_workflow())


def get_export_service() -> ExportService:
    return ExportService(get_repo())


def current_actor(
    x_actor: str | None = Header(default=None),
    x_role: str | None = Header(default=None),
) -> Actor:
    if not x_actor or not x_role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-Actor and X-Role headers are required",
        )
    try:
        role = Role(x_role)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"unknown role '{x_role}'",
        ) from exc
    return Actor(actor_id=x_actor, role=role)


def reset_repo_for_tests() -> None:
    """Clears the cached repository; used by tests to isolate state."""
    get_repo.cache_clear()
