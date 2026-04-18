from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from ..enums import Role
from ..exceptions import PermissionDenied


@dataclass(frozen=True)
class Actor:
    actor_id: str
    role: Role


def require_role(actor: Actor, allowed: Iterable[Role]) -> None:
    if actor.role not in set(allowed):
        raise PermissionDenied(
            f"role {actor.role.value} cannot perform this action"
        )


def is_manager_or_officer(actor: Actor) -> bool:
    return actor.role in {Role.OFFICER, Role.MANAGER}
