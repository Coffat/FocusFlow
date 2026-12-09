"""Pure SRL review logic for Weekly / Monthly reviews (UC-21). No I/O, no clock, no LLM.

The LLM only *phrases* feedback. What the review says about progress is decided here:

* ``build_insights``: trend (UP/DOWN/FLAT/UNKNOWN) and the main bottleneck, from numbers only;
* ``propose_action_items``: 1–3 MEASURABLE commitments targeting that bottleneck, each bound to a
  whitelisted metric so next period can check it automatically;
* ``evaluate_action_followup``: scores last period's commitments against this period's metrics
  (AUTO_MET / AUTO_MISSED) or the learner's own tick (DONE / NOT_DONE) — closing the SRL loop;
* ``contradicts_trend``: rejects LLM text that praises improvement while the numbers went down.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class Trend(StrEnum):
    UP = "UP"
    DOWN = "DOWN"
    FLAT = "FLAT"
    UNKNOWN = "UNKNOWN"


class Bottleneck(StrEnum):
    NO_PRACTICE = "NO_PRACTICE"
    OVERDUE = "OVERDUE"
    LOW_ADHERENCE = "LOW_ADHERENCE"
    PENDING_REMEDIATION = "PENDING_REMEDIATION"
    LOW_MASTERY = "LOW_MASTERY"
    NONE = "NONE"


class FollowupStatus(StrEnum):
    AUTO_MET = "AUTO_MET"
    AUTO_MISSED = "AUTO_MISSED"
    DONE = "DONE"
    NOT_DONE = "NOT_DONE"
    UNREPORTED = "UNREPORTED"


# metric_key -> comparator. Only these keys may back an action item (LLM output is filtered).
METRIC_COMPARATORS: Mapping[str, str] = {
    "completed_minutes": ">=",
    "completed_sessions_count": ">=",
    "completed_tasks_count": ">=",
    "adherence_rate_pct": ">=",
    "overdue_tasks_count": "<=",
    "revision_tasks_completed_count": ">=",
    "proofs_passed_count": ">=",
}

TREND_THRESHOLD_PCT = 10.0
ADHERENCE_TARGET_PCT = 80.0
LOW_MASTERY_THRESHOLD = 0.6
_MAX_MEASURABLE_ITEMS = 2
_MAX_LLM_ITEMS = 2

_PRAISE_PATTERN = re.compile(
    r"\b(tăng|tiến bộ|cải thiện|tốt hơn|vượt trội|nhiều hơn tuần trước)\b", re.IGNORECASE
)


@dataclass(frozen=True, slots=True)
class ReviewInsights:
    trend: Trend
    bottleneck: Bottleneck
    positive_signal: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "trend": self.trend.value,
            "main_bottleneck": self.bottleneck.value,
            "positive_signal": self.positive_signal,
        }


def _num(summary: Mapping[str, Any], key: str) -> float | None:
    value = summary.get(key)
    if isinstance(value, bool) or value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def build_insights(summary: Mapping[str, Any]) -> ReviewInsights:
    delta = _num(summary, "week_over_week_delta_pct")
    if delta is None:
        trend = Trend.UNKNOWN
    elif delta >= TREND_THRESHOLD_PCT:
        trend = Trend.UP
    elif delta <= -TREND_THRESHOLD_PCT:
        trend = Trend.DOWN
    else:
        trend = Trend.FLAT

    completed = _num(summary, "completed_minutes") or 0.0
    overdue = _num(summary, "overdue_tasks_count") or 0.0
    adherence = _num(summary, "adherence_rate_pct")
    needs_review = _num(summary, "proofs_needs_review_count") or 0.0
    revisions = _num(summary, "revision_tasks_completed_count") or 0.0
    avg_mastery = _num(summary, "avg_mastery_score")

    if completed <= 0:
        bottleneck = Bottleneck.NO_PRACTICE
    elif overdue > 0:
        bottleneck = Bottleneck.OVERDUE
    elif adherence is not None and adherence < ADHERENCE_TARGET_PCT:
        bottleneck = Bottleneck.LOW_ADHERENCE
    elif needs_review > 0 and revisions <= 0:
        bottleneck = Bottleneck.PENDING_REMEDIATION
    elif avg_mastery is not None and avg_mastery < LOW_MASTERY_THRESHOLD:
        bottleneck = Bottleneck.LOW_MASTERY
    else:
        bottleneck = Bottleneck.NONE

    positive: str | None = None
    if trend is Trend.UP:
        positive = "STUDY_TIME_UP"
    elif adherence is not None and adherence >= ADHERENCE_TARGET_PCT:
        positive = "ON_PLAN"
    elif revisions > 0:
        positive = "REVISION_DONE"
    return ReviewInsights(trend=trend, bottleneck=bottleneck, positive_signal=positive)


def propose_action_items(
    summary: Mapping[str, Any], insights: ReviewInsights
) -> list[dict[str, Any]]:
    """Deterministic, measurable commitments aimed at the main bottleneck (max 2)."""
    items: list[dict[str, Any]] = []
    planned = _num(summary, "planned_minutes") or 0.0
    completed = _num(summary, "completed_minutes") or 0.0
    overdue = int(_num(summary, "overdue_tasks_count") or 0)

    def add(item_id: str, text: str, metric_key: str, target: float) -> None:
        items.append(
            {
                "id": item_id,
                "text": text,
                "metric_key": metric_key,
                "target_value": target,
                "comparator": METRIC_COMPARATORS[metric_key],
            }
        )

    match insights.bottleneck:
        case Bottleneck.NO_PRACTICE:
            add(
                "a_sessions",
                "Hoàn thành ít nhất 3 phiên học trong kỳ tới.",
                "completed_sessions_count",
                3,
            )
        case Bottleneck.OVERDUE:
            add(
                "a_overdue", f"Xử lý hết {overdue} nhiệm vụ đang quá hạn.", "overdue_tasks_count", 0
            )
        case Bottleneck.LOW_ADHERENCE:
            add(
                "a_adherence",
                f"Hoàn thành ít nhất {int(ADHERENCE_TARGET_PCT)}% nhiệm vụ theo kế hoạch.",
                "adherence_rate_pct",
                ADHERENCE_TARGET_PCT,
            )
        case Bottleneck.PENDING_REMEDIATION:
            add(
                "a_revision",
                "Hoàn thành buổi ôn tập bù cho cột mốc kiểm tra kiến thức chưa đạt.",
                "revision_tasks_completed_count",
                1,
            )
        case Bottleneck.LOW_MASTERY:
            add(
                "a_prove",
                "Làm lại bài kiểm tra kiến thức cho cột mốc yếu nhất sau khi ôn.",
                "proofs_passed_count",
                1,
            )
        case Bottleneck.NONE:
            pass

    if planned > 0 and completed < planned and insights.bottleneck is not Bottleneck.NO_PRACTICE:
        target = int(round(min(planned, max(completed * 1.1, completed + 30))))
        add("a_minutes", f"Học tối thiểu {target} phút trong kỳ tới.", "completed_minutes", target)
    if not items:
        target = int(max(completed, 60))
        add(
            "a_keep",
            f"Giữ nhịp học tối thiểu {target} phút trong kỳ tới.",
            "completed_minutes",
            target,
        )
    return items[:_MAX_MEASURABLE_ITEMS]


def merge_llm_action_items(
    deterministic: Sequence[Mapping[str, Any]], llm_texts: Sequence[str]
) -> list[dict[str, Any]]:
    """Measurable items first (max 2), then up to 2 personalised LLM suggestions (unmeasured)."""
    merged = [dict(item) for item in deterministic][:_MAX_MEASURABLE_ITEMS]
    seen = {str(item.get("text", "")).strip().lower() for item in merged}
    llm_added = 0
    for idx, text in enumerate(llm_texts):
        cleaned = text.strip().lstrip("-•* ").strip()
        if not cleaned or cleaned.lower() in seen or llm_added >= _MAX_LLM_ITEMS:
            continue
        llm_added += 1
        merged.append({"id": f"a_llm_{idx + 1}", "text": cleaned[:300], "metric_key": None})
        seen.add(cleaned.lower())
    return merged


def evaluate_action_followup(
    previous_items: Sequence[Mapping[str, Any]],
    summary: Mapping[str, Any],
    learner_marks: Mapping[str, bool] | None = None,
) -> list[dict[str, Any]]:
    marks = dict(learner_marks or {})
    results: list[dict[str, Any]] = []
    for item in previous_items:
        item_id = str(item.get("id") or "")
        metric_key = item.get("metric_key")
        target = item.get("target_value")
        comparator = METRIC_COMPARATORS.get(str(metric_key)) if metric_key else None
        actual = _num(summary, str(metric_key)) if metric_key else None
        status: FollowupStatus
        if comparator is not None and actual is not None and isinstance(target, (int, float)):
            met = actual >= float(target) if comparator == ">=" else actual <= float(target)
            status = FollowupStatus.AUTO_MET if met else FollowupStatus.AUTO_MISSED
        elif item_id in marks:
            status = FollowupStatus.DONE if marks[item_id] else FollowupStatus.NOT_DONE
        else:
            status = FollowupStatus.UNREPORTED
        results.append(
            {
                "id": item_id,
                "text": str(item.get("text") or ""),
                "status": status.value,
                "metric_key": metric_key,
                "target_value": target,
                "actual_value": actual,
            }
        )
    return results


def followup_rate_pct(followup: Sequence[Mapping[str, Any]]) -> float | None:
    """Share of last period's commitments that were met (unreported items count as not met)."""
    if not followup:
        return None
    met = sum(
        1 for f in followup if f.get("status") in {FollowupStatus.AUTO_MET, FollowupStatus.DONE}
    )
    return round(met * 100.0 / len(followup), 1)


def contradicts_trend(text: str, trend: Trend) -> bool:
    """True if the text celebrates an increase while the measured trend is DOWN."""
    return trend is Trend.DOWN and bool(_PRAISE_PATTERN.search(text or ""))


__all__ = [
    "Bottleneck",
    "FollowupStatus",
    "METRIC_COMPARATORS",
    "ReviewInsights",
    "Trend",
    "build_insights",
    "contradicts_trend",
    "evaluate_action_followup",
    "followup_rate_pct",
    "merge_llm_action_items",
    "propose_action_items",
]
