from __future__ import annotations


class DisputeTrackerError(Exception):
    """Base error for the dispute tracker domain."""


class NotFound(DisputeTrackerError):
    """Raised when an entity is not present in the repository."""


class InvalidTransition(DisputeTrackerError):
    """Raised when a status transition is not permitted by the workflow."""


class ValidationError(DisputeTrackerError):
    """Raised for domain-level validation failures beyond pydantic."""


class PermissionDenied(DisputeTrackerError):
    """Raised when the current actor role cannot perform an action."""


class DuplicateEvidence(DisputeTrackerError):
    """Raised when identical evidence (same hash) is attached twice."""
