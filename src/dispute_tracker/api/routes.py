from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse

from ..enums import Role
from ..exceptions import (
    DuplicateEvidence,
    InvalidTransition,
    NotFound,
    PermissionDenied,
    ValidationError,
)
from ..models import (
    AppealRequest,
    AttachEvidenceRequest,
    CloseRequest,
    Dispute,
    FileDisputeRequest,
    RecordDecisionRequest,
    ScheduleHearingRequest,
)
from ..services.decisions import DecisionService
from ..services.evidence import EvidenceService
from ..services.export import ExportService
from ..services.workflow import DisputeWorkflow
from .deps import (
    current_actor,
    get_decision_service,
    get_evidence_service,
    get_export_service,
    get_repo,
    get_workflow,
)
from .roles import Actor, require_role

router = APIRouter(prefix="/disputes", tags=["disputes"])


def _map_domain_exc(exc: Exception) -> HTTPException:
    if isinstance(exc, NotFound):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, InvalidTransition):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, DuplicateEvidence):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, ValidationError):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        )
    if isinstance(exc, PermissionDenied):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=500, detail="internal error")


@router.post("", response_model=Dispute, status_code=status.HTTP_201_CREATED)
def file_dispute(
    payload: FileDisputeRequest,
    actor: Actor = Depends(current_actor),
    workflow: DisputeWorkflow = Depends(get_workflow),
) -> Dispute:
    try:
        require_role(actor, {Role.IMPORTER, Role.MANAGER})
        return workflow.file_dispute(payload, actor=actor.actor_id)
    except Exception as exc:
        raise _map_domain_exc(exc) from exc


@router.get("", response_model=list[Dispute])
def list_disputes(
    importer_id: str | None = Query(default=None),
    officer_id: str | None = Query(default=None),
    actor: Actor = Depends(current_actor),
    repo=Depends(get_repo),
) -> list[Dispute]:
    if actor.role == Role.IMPORTER:
        importer_id = actor.actor_id
    return repo.list(importer_id=importer_id, officer_id=officer_id)


@router.get("/{dispute_id}", response_model=Dispute)
def get_dispute(
    dispute_id: UUID,
    actor: Actor = Depends(current_actor),
    repo=Depends(get_repo),
) -> Dispute:
    dispute = repo.get(dispute_id)
    if dispute is None:
        raise HTTPException(status_code=404, detail="dispute not found")
    if actor.role == Role.IMPORTER and dispute.importer_id != actor.actor_id:
        raise HTTPException(status_code=403, detail="forbidden")
    return dispute


@router.post("/{dispute_id}/start-review", response_model=Dispute)
def start_review(
    dispute_id: UUID,
    officer_id: str = Query(min_length=1, max_length=64),
    actor: Actor = Depends(current_actor),
    workflow: DisputeWorkflow = Depends(get_workflow),
) -> Dispute:
    try:
        require_role(actor, {Role.OFFICER, Role.MANAGER})
        return workflow.start_review(dispute_id, officer_id, actor.actor_id)
    except Exception as exc:
        raise _map_domain_exc(exc) from exc


@router.post("/{dispute_id}/evidence", response_model=Dispute)
def attach_evidence(
    dispute_id: UUID,
    payload: AttachEvidenceRequest,
    actor: Actor = Depends(current_actor),
    service: EvidenceService = Depends(get_evidence_service),
    repo=Depends(get_repo),
) -> Dispute:
    try:
        require_role(actor, {Role.IMPORTER, Role.OFFICER, Role.MANAGER})
        service.attach(
            dispute_id=dispute_id,
            kind=payload.kind,
            file_ref=payload.file_ref,
            content=payload.content,
            description=payload.description,
        )
        updated = repo.get(dispute_id)
        if updated is None:
            raise NotFound("dispute not found after update")
        return updated
    except Exception as exc:
        raise _map_domain_exc(exc) from exc


@router.post("/{dispute_id}/hearing", response_model=Dispute)
def schedule_hearing(
    dispute_id: UUID,
    payload: ScheduleHearingRequest,
    actor: Actor = Depends(current_actor),
    workflow: DisputeWorkflow = Depends(get_workflow),
) -> Dispute:
    try:
        require_role(actor, {Role.OFFICER, Role.MANAGER})
        return workflow.schedule_hearing(
            dispute_id=dispute_id,
            scheduled_for=payload.scheduled_for,
            officer_id=payload.officer_id,
            actor=actor.actor_id,
        )
    except Exception as exc:
        raise _map_domain_exc(exc) from exc


@router.post("/{dispute_id}/decision", response_model=Dispute)
def record_decision(
    dispute_id: UUID,
    payload: RecordDecisionRequest,
    actor: Actor = Depends(current_actor),
    service: DecisionService = Depends(get_decision_service),
    repo=Depends(get_repo),
) -> Dispute:
    try:
        require_role(actor, {Role.OFFICER, Role.MANAGER})
        service.record(
            dispute_id=dispute_id,
            outcome=payload.outcome,
            reasoning_text=payload.reasoning_text,
            decided_by=payload.decided_by,
            relief_amount=payload.relief_amount,
            actor=actor.actor_id,
        )
        updated = repo.get(dispute_id)
        if updated is None:
            raise NotFound("dispute not found after update")
        return updated
    except Exception as exc:
        raise _map_domain_exc(exc) from exc


@router.post("/{dispute_id}/appeal", response_model=Dispute)
def appeal(
    dispute_id: UUID,
    payload: AppealRequest,
    actor: Actor = Depends(current_actor),
    workflow: DisputeWorkflow = Depends(get_workflow),
) -> Dispute:
    try:
        require_role(actor, {Role.IMPORTER, Role.MANAGER})
        return workflow.appeal(dispute_id, payload.reason, actor.actor_id)
    except Exception as exc:
        raise _map_domain_exc(exc) from exc


@router.post("/{dispute_id}/close", response_model=Dispute)
def close(
    dispute_id: UUID,
    payload: CloseRequest,
    actor: Actor = Depends(current_actor),
    workflow: DisputeWorkflow = Depends(get_workflow),
) -> Dispute:
    try:
        require_role(actor, {Role.OFFICER, Role.MANAGER})
        return workflow.close(dispute_id, actor.actor_id, payload.note)
    except Exception as exc:
        raise _map_domain_exc(exc) from exc


@router.get("/{dispute_id}/export", response_class=PlainTextResponse)
def export_package(
    dispute_id: UUID,
    actor: Actor = Depends(current_actor),
    service: ExportService = Depends(get_export_service),
) -> str:
    try:
        require_role(actor, {Role.OFFICER, Role.MANAGER})
        return service.build_package(dispute_id)
    except Exception as exc:
        raise _map_domain_exc(exc) from exc
