from __future__ import annotations

from enum import Enum


class DisputeStatus(str, Enum):
    FILED = "Filed"
    UNDER_REVIEW = "UnderReview"
    HEARING_SCHEDULED = "HearingScheduled"
    DECIDED = "Decided"
    APPEALED = "Appealed"
    CLOSED = "Closed"


class GroundsEnum(str, Enum):
    INCORRECT_CLASSIFICATION = "IncorrectClassification"
    INCORRECT_VALUATION = "IncorrectValuation"
    ORIGIN_CHALLENGE = "OriginChallenge"
    PROCEDURAL_ERROR = "ProceduralError"
    OTHER = "Other"


class OutcomeEnum(str, Enum):
    UPHELD = "Upheld"
    PARTIALLY_UPHELD = "PartiallyUpheld"
    REJECTED = "Rejected"
    REMITTED = "Remitted"


class EvidenceKind(str, Enum):
    INVOICE = "Invoice"
    PACKING_LIST = "PackingList"
    SURVEYOR_REPORT = "SurveyorReport"
    EXPERT_OPINION = "ExpertOpinion"
    CORRESPONDENCE = "Correspondence"


class Role(str, Enum):
    IMPORTER = "Importer"
    OFFICER = "Officer"
    MANAGER = "Manager"
