from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from src.planning.application.services.learning_resource_discovery import (
    KNOWN_CATALOG_DOMAINS,
    domains_compatible,
    infer_domain_context,
    match_task_fallback_resources,
    resolve_resource_domains,
)
from src.planning.domain.models.knowledge_concept import LearningResource
from src.planning.domain.models.milestone import Milestone
from src.planning.domain.services.validation_types import (
    ConstraintViolationDTO,
    safe_parse_iso_date,
)


class GenerationStrategy(StrEnum):
    FULL_SCOPE = "FULL_SCOPE"
    FIT_CAPACITY = "FIT_CAPACITY"


class FeasibilityStatus(StrEnum):
    FEASIBLE = "FEASIBLE"
    PARTIAL = "PARTIAL"
    INFEASIBLE = "INFEASIBLE"


@dataclass(frozen=True, slots=True)
class FeasibilityAssessment:
    status: FeasibilityStatus
    required_minutes: int
    available_minutes: int
    scheduled_minutes: int
    schedulable_ratio: float
    unscheduled_minutes: int
    reason_codes: tuple[str, ...]
    recommended_actions: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status.value,
            "required_minutes": self.required_minutes,
            "available_minutes": self.available_minutes,
            "scheduled_minutes": self.scheduled_minutes,
            "schedulable_ratio": self.schedulable_ratio,
            "unscheduled_minutes": self.unscheduled_minutes,
            "reason_codes": list(self.reason_codes),
            "recommended_actions": list(self.recommended_actions),
        }


def assess_schedule_feasibility(
    tasks: Sequence[dict[str, Any]],
    *,
    available_minutes: int,
) -> FeasibilityAssessment:
    required = sum(max(0, int(task.get("estimated_minutes", 0) or 0)) for task in tasks)
    scheduled_from_proposal = sum(
        max(0, int(task.get("estimated_minutes", 0) or 0))
        for task in tasks
        if safe_parse_iso_date(task.get("scheduled_date")) is not None
    )
    scheduled = min(scheduled_from_proposal, max(0, available_minutes))
    ratio = 1.0 if required == 0 else min(1.0, scheduled / required)
    no_capacity = available_minutes <= 0 or scheduled <= 0
    reasons: tuple[str, ...]
    actions: tuple[str, ...]
    if no_capacity or ratio < 0.25:
        status = FeasibilityStatus.INFEASIBLE
        reasons = ("NO_VALID_CAPACITY",) if no_capacity else ("SCHEDULABLE_RATIO_BELOW_25_PERCENT",)
        actions = ("CHANGE_DEADLINE", "INCREASE_AVAILABILITY", "REDUCE_GOAL_SCOPE")
    elif scheduled < required:
        status = FeasibilityStatus.PARTIAL
        reasons = ("DEADLINE_CAPACITY_EXCEEDED",)
        actions = ("KEEP_BACKLOG", "EDIT_SCOPE_MANUALLY", "REGENERATE_ROADMAP_FIT_CAPACITY")
    else:
        status = FeasibilityStatus.FEASIBLE
        reasons = ()
        actions = ("APPLY",)
    return FeasibilityAssessment(
        status=status,
        required_minutes=required,
        available_minutes=max(0, available_minutes),
        scheduled_minutes=scheduled,
        schedulable_ratio=round(ratio, 4),
        unscheduled_minutes=max(0, required - scheduled),
        reason_codes=reasons,
        recommended_actions=actions,
    )


def validate_adaptive_milestones(
    milestones: Sequence[dict[str, Any]],
    *,
    prerequisite_graphs: Sequence[Any] = (),
) -> list[ConstraintViolationDTO]:
    violations: list[ConstraintViolationDTO] = []
    if not milestones:
        return [
            ConstraintViolationDTO(
                task_index=None,
                field="milestones",
                rule_code="EMPTY_MILESTONE_LIST",
                expected_bound="At least one milestone",
                actual_value="0 milestones",
                suggested_fix="Cần tạo ít nhất một cột mốc học tập phù hợp.",
            )
        ]
    orders: list[int] = []
    normalized_titles: Counter[str] = Counter()
    concept_first_order: dict[str, int] = {}
    duplicate_concepts: list[str] = []
    for idx, item in enumerate(milestones):
        seq = int(item.get("sequence_order", 0) or 0)
        orders.append(seq)
        effective_seq = seq if seq > 0 else (idx + 1)
        title = str(item.get("title", "")).strip()
        normalized_titles[" ".join(title.lower().split())] += 1
        outcomes = item.get("learning_outcomes")
        criteria = str(item.get("completion_criteria", "")).strip()
        effort = int(item.get("estimated_effort_minutes", 0) or 0)
        if not title:
            violations.append(_violation(idx, "title", "EMPTY_MILESTONE_TITLE", "Non-empty"))
        if not isinstance(outcomes, list) or not [o for o in outcomes if str(o).strip()]:
            violations.append(
                _violation(
                    idx, "learning_outcomes", "MISSING_LEARNING_OUTCOMES", "At least one outcome"
                )
            )
        if not criteria:
            violations.append(
                _violation(
                    idx, "completion_criteria", "MISSING_COMPLETION_CRITERIA", "Measurable criteria"
                )
            )
        if effort <= 0:
            violations.append(
                _violation(
                    idx, "estimated_effort_minutes", "INVALID_MILESTONE_EFFORT", "> 0 minutes"
                )
            )
        raw_req_concepts = item.get("required_concepts")
        if isinstance(raw_req_concepts, Sequence) and not isinstance(
            raw_req_concepts, (str, bytes)
        ):
            for raw_concept in raw_req_concepts:
                ckey = str(raw_concept).strip().lower()
                if not ckey:
                    continue
                if ckey in concept_first_order and concept_first_order[ckey] != effective_seq:
                    duplicate_concepts.append(ckey)
                else:
                    concept_first_order.setdefault(ckey, effective_seq)
    expected = list(range(1, len(milestones) + 1))
    if sorted(orders) != expected:
        violations.append(
            _violation(
                None, "sequence_order", "INVALID_MILESTONE_SEQUENCE_ORDER", f"1..{len(milestones)}"
            )
        )
    for title, count in normalized_titles.items():
        if title and count > 1:
            violations.append(
                _violation(
                    None, "title", "DUPLICATE_MILESTONE", f"Unique titles; duplicate={title}"
                )
            )
    for dup in sorted(set(duplicate_concepts)):
        violations.append(
            _violation(
                None,
                "required_concepts",
                "DUPLICATE_REQUIRED_CONCEPT",
                f"Each required_concept assigned to a single primary milestone; duplicate={dup}",
            )
        )

    seen_inversions: set[tuple[str, str]] = set()
    for graph in prerequisite_graphs:
        raw_edges = (
            graph.get("edges", ()) if isinstance(graph, dict) else getattr(graph, "edges", ())
        )
        for edge in raw_edges or ():
            rel_raw = (
                edge.get("relation_type", "REQUIRES")
                if isinstance(edge, dict)
                else getattr(edge, "relation_type", "REQUIRES")
            )
            if str(getattr(rel_raw, "value", rel_raw)).strip().upper() != "REQUIRES":
                continue
            if isinstance(edge, dict):
                raw_prereq = (
                    edge.get("prerequisite_concept_key")
                    or edge.get("prerequisite_concept_id")
                    or ""
                )
                raw_target = edge.get("concept_key") or edge.get("source_concept_id") or ""
            else:
                raw_prereq = getattr(edge, "prerequisite_concept_key", "") or getattr(
                    edge, "prerequisite_concept_id", ""
                )
                raw_target = getattr(edge, "concept_key", "") or getattr(
                    edge, "source_concept_id", ""
                )
            prereq = str(raw_prereq).strip().lower()
            target = str(raw_target).strip().lower()
            if (
                prereq
                and target
                and prereq in concept_first_order
                and target in concept_first_order
                and concept_first_order[prereq] > concept_first_order[target]
                and (prereq, target) not in seen_inversions
            ):
                seen_inversions.add((prereq, target))
                violations.append(
                    ConstraintViolationDTO(
                        task_index=None,
                        field="required_concepts",
                        rule_code="PREREQUISITE_ORDER_INVERSION",
                        expected_bound=(
                            f"Prerequisite '{prereq}' must not appear after '{target}'"
                        ),
                        actual_value=(
                            f"{prereq}@M{concept_first_order[prereq]} > "
                            f"{target}@M{concept_first_order[target]}"
                        ),
                        suggested_fix=(
                            f"Đưa khái niệm tiên quyết '{prereq}' lên trước hoặc cùng cột mốc với '{target}'."
                        ),
                    )
                )
    return violations


def validate_task_coverage(
    tasks: Sequence[dict[str, Any]],
    milestones: Sequence[Milestone],
    *,
    completed_tasks: Sequence[dict[str, Any]] = (),
) -> list[ConstraintViolationDTO]:
    violations: list[ConstraintViolationDTO] = []
    tasks_by_mid: dict[str, list[tuple[int, dict[str, Any]]]] = defaultdict(list)
    normalized_titles: Counter[str] = Counter()
    for idx, task in enumerate(tasks):
        tasks_by_mid[str(task.get("milestone_id"))].append((idx, task))
        normalized_titles[" ".join(str(task.get("title", "")).lower().split())] += 1
        for field_name in ("learning_objective", "completion_criteria"):
            if not str(task.get(field_name, "")).strip():
                violations.append(
                    _violation(
                        idx,
                        field_name,
                        f"MISSING_TASK_{field_name.upper()}",
                        "Non-empty measurable text",
                    )
                )

    for c_idx, c_task in enumerate(completed_tasks, start=len(tasks)):
        tasks_by_mid[str(c_task.get("milestone_id"))].append((c_idx, c_task))

    for milestone in milestones:
        grouped = tasks_by_mid.get(str(milestone.id), [])
        if not grouped:
            violations.append(
                _violation(None, "milestone_id", "MILESTONE_WITHOUT_TASKS", str(milestone.id))
            )
            continue
        covered_outcomes = {
            str(outcome_id)
            for _, task in grouped
            for outcome_id in task.get("covered_outcome_ids", [])
        }
        expected_outcomes = {
            f"M{milestone.sequence_order}-O{i}"
            for i in range(1, len(milestone.learning_outcomes) + 1)
        }
        missing_outcomes = sorted(expected_outcomes - covered_outcomes)
        if missing_outcomes:
            violations.append(
                _violation(
                    None,
                    "covered_outcome_ids",
                    "MILESTONE_OUTCOMES_NOT_COVERED",
                    ",".join(missing_outcomes),
                )
            )
        covered_concepts = {
            str(concept).strip().lower()
            for _, task in grouped
            for concept in task.get("concept_ids", [])
        }
        missing_concepts = sorted(
            concept
            for concept in milestone.required_concepts
            if concept.lower() not in covered_concepts
        )
        if missing_concepts:
            violations.append(
                _violation(
                    None, "concept_ids", "REQUIRED_CONCEPTS_NOT_COVERED", ",".join(missing_concepts)
                )
            )
        task_effort = sum(max(0, int(task.get("estimated_minutes", 0) or 0)) for _, task in grouped)
        milestone_effort = milestone.estimated_effort_minutes
        if milestone_effort > 0 and (
            task_effort < milestone_effort * 0.25 or task_effort > milestone_effort * 2
        ):
            violations.append(
                _violation(
                    None,
                    "estimated_minutes",
                    "MILESTONE_TASK_EFFORT_MISMATCH",
                    f"25%..200% of milestone effort ({milestone_effort} minutes)",
                )
            )

    for title, count in normalized_titles.items():
        if title and count > 1:
            violations.append(_violation(None, "title", "DUPLICATE_TASK", title))
    return violations


def _violation(
    task_index: int | None, field: str, code: str, expected: str
) -> ConstraintViolationDTO:
    return ConstraintViolationDTO(
        task_index=task_index,
        field=field,
        rule_code=code,
        expected_bound=expected,
        actual_value="Invalid or missing",
        suggested_fix=f"Vui lòng điều chỉnh: {expected}.",
    )


from src.planning.application.services.preliminary_feasibility_service import (  # noqa: E402
    resolve_effective_milestones_for_proposal as resolve_effective_milestones_for_proposal,
)


def resolve_task_resources_from_tool_results(
    proposal_data: dict[str, Any],
    collected_resources: Sequence[LearningResource | dict[str, Any]],
    *,
    strict: bool = True,
    fallback_on_empty: bool = False,
    goal_title: str = "",
    milestone_title: str = "",
) -> dict[str, Any]:
    """Resolve `resource_ids` on each task against verified tool results; drop hallucinated IDs."""
    if not isinstance(proposal_data, dict):
        return proposal_data
    raw_tasks = proposal_data.get("tasks")
    if not isinstance(raw_tasks, list):
        return proposal_data

    resource_lookup: dict[str, dict[str, str]] = {}
    for item in collected_resources:
        if isinstance(item, LearningResource):
            r_dict = item.to_dict()
            rid = item.resource_id
        elif isinstance(item, dict):
            rid = str(item.get("resource_id") or "").strip()
            r_dict = {
                "resource_id": rid,
                "title": str(item.get("title") or "").strip(),
                "url": str(item.get("url") or "").strip(),
                "type": str(item.get("type") or item.get("resource_type") or "DOCS").strip(),
                "resource_type": str(
                    item.get("resource_type") or item.get("type") or "DOCS"
                ).strip(),
                "description": str(item.get("description") or "").strip(),
                "domain": str(item.get("domain") or "").strip(),
                "concept_id": str(item.get("concept_id") or "").strip(),
            }
        else:
            continue
        if rid:
            resource_lookup[rid] = r_dict

    resolved_tasks: list[Any] = []
    for task in raw_tasks:
        if not isinstance(task, dict):
            resolved_tasks.append(task)
            continue
        t_copy = dict(task)
        has_resource_ids_field = "resource_ids" in t_copy
        raw_rids = t_copy.get("resource_ids")
        if isinstance(raw_rids, list):
            clean_rids: list[str] = []
            for raw_id in raw_rids:
                rid_str = str(raw_id or "").strip()
                if rid_str and rid_str not in clean_rids:
                    clean_rids.append(rid_str)
                if len(clean_rids) >= 3:
                    break
            t_copy["resource_ids"] = clean_rids
            if not resource_lookup:
                t_copy["learning_resources"] = []
            else:
                has_domain_context = bool(
                    (goal_title or "").strip() or (milestone_title or "").strip()
                )
                task_concepts = {
                    str(c).strip().lower()
                    for c in (t_copy.get("concept_ids") or ())
                    if str(c).strip()
                }
                if has_domain_context:
                    task_text = " ".join(
                        str(t_copy.get(k) or "").strip()
                        for k in ("title", "learning_objective", "description")
                    )
                    ctx_domains = infer_domain_context(
                        f"{goal_title} {milestone_title} {task_text}"
                    )
                    target_domains = (
                        ctx_domains
                        if ctx_domains
                        else infer_domain_context(" ".join(sorted(task_concepts)))
                    )
                else:
                    target_domains = set()

                kept_resources: list[dict[str, str]] = []
                kept_ids: list[str] = []
                for rid in clean_rids:
                    res_item = resource_lookup.get(rid)
                    if res_item is None:
                        continue
                    if has_domain_context:
                        r_dom = res_item.get("domain", "").strip().lower()
                        r_cid = res_item.get("concept_id", "").strip().lower()
                        is_learner_material = r_dom == "learner-material" or rid.startswith("src-")
                        is_grounded = rid.startswith("grounded_")
                        is_concept_match = bool(r_cid and r_cid in task_concepts)
                        if not is_learner_material and not is_concept_match:
                            r_domains = resolve_resource_domains(
                                domain=r_dom,
                                title=res_item.get("title", ""),
                                concept_id=r_cid,
                                url=res_item.get("url", ""),
                            )
                            if is_grounded and r_dom not in KNOWN_CATALOG_DOMAINS:
                                if (
                                    target_domains
                                    and r_domains
                                    and not domains_compatible(target_domains, r_domains)
                                ):
                                    continue
                            elif r_domains and not domains_compatible(target_domains, r_domains):
                                continue
                    kept_resources.append(dict(res_item))
                    kept_ids.append(rid)
                t_copy["learning_resources"] = kept_resources
                if has_domain_context:
                    t_copy["resource_ids"] = kept_ids
        elif strict or has_resource_ids_field:
            t_copy["resource_ids"] = []
            t_copy["learning_resources"] = []

        if fallback_on_empty and resource_lookup and not t_copy.get("learning_resources"):
            matched = match_task_fallback_resources(
                t_copy,
                list(resource_lookup.values()),
                goal_title=goal_title,
                milestone_title=milestone_title,
                limit=3,
            )
            if matched:
                t_copy["learning_resources"] = matched
                t_copy["resource_ids"] = [
                    str(item["resource_id"]) for item in matched if item.get("resource_id")
                ]

        resolved_tasks.append(t_copy)

    return {**proposal_data, "tasks": resolved_tasks}
