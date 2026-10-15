"""Goal scoping rules for Learner Memory (pure domain logic, no I/O).

Memories fall into three groups:

* **Global** learner traits that hold across goals: learning pace (time rhythm).
* **Goal-scoped** facts that only make sense for one learning domain: learning style (the
  clarifier offers domain-specific options, e.g. "JLPT grammar + listening"), prior knowledge,
  practical experience and desired depth. Their keys embed the goal id (``<base>:goal:<goal_id>``); legacy
  rows without that suffix are bound through ``value["goal_id"]``.
* **Execution evidence** bound to a roadmap or milestone: Prove Mode
  (``prove_mode:milestone:<milestone_id>``) and Weekly Review (``weekly_review:<roadmap_id>:<date>``),
  optionally carrying ``value["roadmap_id"]``.

A memory is visible to a goal when it is global or bound to that goal / one of its roadmaps /
milestones. Goal-scoped facts with no resolvable goal are hidden rather than leaked.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

GOAL_SCOPED_KEY_BASES: tuple[str, ...] = (
    "preference:learning_style",
    "background:prior_knowledge",
    "background:practical_experience",
    "preference:desired_depth",
)
GLOBAL_KEY_BASES: tuple[str, ...] = ("constraint:learning_pace",)
_GOAL_SUFFIX = ":goal:"
_PROVE_PREFIX = "prove_mode:milestone:"
_WEEKLY_PREFIX = "weekly_review:"


def _parse_uuid(raw: Any) -> UUID | None:
    if isinstance(raw, UUID):
        return raw
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        return UUID(raw.strip())
    except ValueError:
        return None


def goal_scoped_memory_key(base_key: str, goal_id: UUID) -> str:
    return f"{base_key}{_GOAL_SUFFIX}{goal_id}"


def is_goal_scoped_memory_key(memory_key: str) -> bool:
    return memory_key.startswith(GOAL_SCOPED_KEY_BASES)


@dataclass(frozen=True, slots=True)
class MemoryScopeRef:
    goal_id: UUID | None = None
    roadmap_id: UUID | None = None
    milestone_id: UUID | None = None
    is_unbound: bool = False

    @property
    def is_global(self) -> bool:
        return (
            not self.is_unbound
            and self.goal_id is None
            and self.roadmap_id is None
            and self.milestone_id is None
        )


def resolve_memory_scope(memory_key: str, value: Mapping[str, Any] | None) -> MemoryScopeRef:
    key = memory_key.strip()
    payload: Mapping[str, Any] = value or {}
    if key.startswith(GLOBAL_KEY_BASES):
        return MemoryScopeRef()

    if is_goal_scoped_memory_key(key):
        goal_id = None
        if _GOAL_SUFFIX in key:
            goal_id = _parse_uuid(key.rsplit(_GOAL_SUFFIX, 1)[1])
        if goal_id is None:
            goal_id = _parse_uuid(payload.get("goal_id"))
        return MemoryScopeRef(goal_id=goal_id, is_unbound=goal_id is None)

    milestone_id = _parse_uuid(payload.get("milestone_id"))
    if milestone_id is None and key.startswith(_PROVE_PREFIX):
        milestone_id = _parse_uuid(key.removeprefix(_PROVE_PREFIX).split(":", 1)[0])
    roadmap_id = _parse_uuid(payload.get("roadmap_id"))
    if roadmap_id is None and key.startswith(_WEEKLY_PREFIX):
        roadmap_id = _parse_uuid(key.removeprefix(_WEEKLY_PREFIX).split(":", 1)[0])
    return MemoryScopeRef(roadmap_id=roadmap_id, milestone_id=milestone_id)


def memory_in_scope(
    ref: MemoryScopeRef,
    *,
    goal_id: UUID,
    roadmap_ids: Collection[UUID] = (),
    milestone_ids: Collection[UUID] = (),
) -> bool:
    if ref.is_global:
        return True
    if ref.is_unbound:
        return False
    return (
        (ref.goal_id is not None and ref.goal_id == goal_id)
        or (ref.roadmap_id is not None and ref.roadmap_id in roadmap_ids)
        or (ref.milestone_id is not None and ref.milestone_id in milestone_ids)
    )
