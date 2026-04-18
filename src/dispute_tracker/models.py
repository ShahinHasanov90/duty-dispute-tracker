from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .enums import DisputeStatus, EvidenceKind, GroundsEnum, OutcomeEnum


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    dispute_id: UUID
    kind: EvidenceKind
    file_ref: str = Field(min_length=1, max_length=512)
    hash: str = Field(min_length=16, max_length=128)
    uploaded_on: datetime = Field(default_factory=_utcnow)
    description: Optional[str] = Field(default=None, max_length=1024)


class Communication(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    dispute_id: UUID
    direction: str = Field(pattern=r"^(Inbound|Outbound)$")
    author: str = Field(min_length=1, max_length=128)
    body: str = Field(min_length=1, max_length=8192)
    sent_on: datetime = Field(default_factory=_utcnow)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    dispute_id: UUID
    outcome: OutcomeEnum
    relief_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    reasoning_text: str = Field(min_length=10, max_length=8192)
    decided_on: datetime = Field(default_factory=_utcnow)
    decided_by: str = Field(min_length=1, max_length=128)


class AuditEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    at: datetime = Field(default_factory=_utcnow)
    actor: str
    from_status: Optional[DisputeStatus] = None
    to_status: DisputeStatus
    note: Optional[str] = None


class Dispute(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    declaration_ref: str = Field(min_length=1, max_length=64)
    importer_id: str = Field(min_length=1, max_length=64)
    filed_on: date
    grounds: GroundsEnum
    disputed_amount: Decimal = Field(gt=Decimal("0.00"))
    status: DisputeStatus = DisputeStatus.FILED
    assigned_officer_id: Optional[str] = Field(default=None, max_length=64)
    hearing_scheduled_for: Optional[datetime] = None
    evidence: List[Evidence] = Field(default_factory=list)
    communications: List[Communication] = Field(default_factory=list)
    decisions: List[Decision] = Field(default_factory=list)
    audit: List[AuditEntry] = Field(default_factory=list)

    @field_validator("declaration_ref")
    @classmethod
    def _strip_ref(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("declaration_ref cannot be blank")
        return stripped


class FileDisputeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    declaration_ref: str = Field(min_length=1, max_length=64)
    importer_id: str = Field(min_length=1, max_length=64)
    filed_on: date
    grounds: GroundsEnum
    disputed_amount: Decimal = Field(gt=Decimal("0.00"))


class AttachEvidenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: EvidenceKind
    file_ref: str = Field(min_length=1, max_length=512)
    content: str = Field(min_length=1)
    description: Optional[str] = Field(default=None, max_length=1024)


class ScheduleHearingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scheduled_for: datetime
    officer_id: str = Field(min_length=1, max_length=64)


class RecordDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: OutcomeEnum
    relief_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    reasoning_text: str = Field(min_length=10, max_length=8192)
    decided_by: str = Field(min_length=1, max_length=128)


class AppealRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=5, max_length=2048)


class CloseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: Optional[str] = Field(default=None, max_length=1024)
