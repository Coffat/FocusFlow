"""Deterministic Pedagogy Linter for Tier-1 Validation Gate (Hard fail-closed vs Soft advisory).

Pure Python (<2ms, $0) deterministic pedagogical quality checks that run inside the
validation retry loop (Hard violations trigger structured self-correction; Soft advisories
surface in `advisory_warnings` without causing retries or false-positive job failures).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from src.planning.domain.models.milestone import Milestone
from src.planning.domain.services.validation_types import ConstraintViolationDTO

MILESTONE_PACING_SKEW_HARD_THRESHOLD: float = 0.65
MILESTONE_PACING_SKEW_SOFT_THRESHOLD: float = 0.50
MILESTONE_PACING_SKEW_MIN_MILESTONES: int = 4
MILESTONE_COMMITMENT_MIN_BUDGET_MINUTES: int = 3600
MILESTONE_COMMITMENT_UNDER_UTILIZED_RATIO: float = 0.50

NEAR_DUPLICATE_JACCARD_THRESHOLD: float = 0.75
NEAR_DUPLICATE_MIN_SHARED_TOKENS: int = 2
MAX_NEAR_DUPLICATE_VIOLATIONS: int = 3

MIN_MEASURABLE_CRITERIA_LENGTH: int = 8
MIN_COMPLETION_CRITERIA_LENGTH: int = 15

WEAKNESS_MASTERY_THRESHOLD: float = 0.60
WEAKNESS_TOKEN_COVERAGE_THRESHOLD: float = 0.50

MIN_TASKS_FOR_BALANCE_CHECK: int = 3
HANDS_ON_MIN_ACTIVE_SHARE: float = 0.30
THEORY_HEAVY_SOFT_THRESHOLD: float = 0.75

_STOPWORDS: frozenset[str] = frozenset(
    {
        # Vietnamese
        "học",
        "tìm",
        "hiểu",
        "về",
        "và",
        "các",
        "cơ",
        "bản",
        "cho",
        "của",
        "với",
        "trong",
        "để",
        "một",
        "bài",
        "tập",
        "phần",
        # English
        "learn",
        "study",
        "understand",
        "about",
        "the",
        "and",
        "for",
        "of",
        "with",
        "in",
        "to",
        "a",
        "an",
        "basic",
        "intro",
        "introduction",
    }
)

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
_DIGITS_RE = re.compile(r"\d+")
_SERIES_LABEL_RE = re.compile(
    r"(?<!\w)(?:phần|phan|part|lab|module|bước|buoc|chương|chuong|buổi|buoi|"
    r"step|chapter|unit|lesson|session|bài|bai)\s*(\d+|[ivxlcdm]+)(?!\w)",
    re.IGNORECASE,
)

# Broad bilingual measurable action/deliverable regex covering STEM, languages, law,
# economics, medicine, humanities, and quantitative signals.
_MEASURABLE_CRITERIA_RE = re.compile(
    r"(?:"
    r"(?<!\w)(?:"
    # Vietnamese measurable verbs / deliverables
    r"viết|tạo|xây|triển khai|cài đặt|lập trình|chạy|kiểm thử|giải|phân tích|"
    r"so sánh|tóm tắt|lập bảng|vẽ|thiết kế|trình bày|đọc hiểu|dịch|nói|nghe|"
    r"luyện|làm bài|hoàn thành|đạt|chấm|tự kiểm|ghi chú|bài tập|dự án|báo cáo|"
    r"đề cương|sơ đồ|phản biện|lập luận|chứng minh|tính toán|đối chiếu|mô phỏng|ghi âm|"
    # English measurable verbs / deliverables (with common inflections)
    r"test(?:s|ed|ing)?|flashcard(?:s)?|case\s+stud(?:y|ies)|"
    r"writ(?:e|es|ing|ten)|build(?:s|ing)?|built|implement(?:s|ed|ing)?|"
    r"cod(?:e|es|ed|ing)|run(?:s|ning)?|solv(?:e|es|ed|ing)|"
    r"analy[sz](?:e|es|ed|ing)|compar(?:e|es|ed|ing)|summari[sz](?:e|es|ed|ing)|"
    r"creat(?:e|es|ed|ing)|design(?:s|ed|ing)?|draft(?:s|ed|ing)?|"
    r"practic(?:e|es|ed|ing)|complet(?:e|es|ed|ing)|pass(?:es|ed|ing)?|"
    r"verif(?:y|ies|ied|ying)|diagram(?:s)?|table(?:s)?|essay(?:s)?|"
    r"translat(?:e|es|ed|ing)|speak(?:s|ing)?|listen(?:s|ed|ing)?|"
    r"quiz(?:zes)?|exercis(?:e|es)|project(?:s)?|report(?:s)?|checklist(?:s)?|"
    r"outline(?:s|d|ing)?|prov(?:e|es|ed|ing)|calculat(?:e|es|ed|ing)|"
    r"simulat(?:e|es|ed|ing)|record(?:s|ed|ing)?"
    r")(?!\w)"
    r"|>=|<=|%|\d+"
    r")",
    re.IGNORECASE,
)

_VAGUE_CRITERIA_RE = re.compile(
    r"(?<!\w)(?:"
    r"hiểu rõ|nắm vững|tìm hiểu|biết cách|làm quen|đọc qua|xem video|nắm được|hiểu được|"
    r"understand(?:s|ing)?|learn(?:s|ing)?\s+about|familiariz(?:e|es|ed|ing)|"
    r"get\s+to\s+know|read\s+through|watch(?:es|ed|ing)?"
    r")(?!\w)",
    re.IGNORECASE,
)

_HANDS_ON_PREFERENCE_RE = re.compile(
    r"(?<!\w)(?:"
    r"hands[\s-]on|thực hành|thuc hanh|project(?:s)?|dự án|du an|"
    r"coding|lập trình|lap trinh|case\s+stud(?:y|ies)|luyện đề|luyen de|"
    r"bài tập|bai tap|practice[\s-]first|learn\s+by\s+doing"
    r")(?!\w)",
    re.IGNORECASE,
)

_THEORY_PREFERENCE_EXCLUSION_RE = re.compile(
    r"(?<!\w)(?:"
    r"ưu tiên lý thuyết|uu tien ly thuyet|lý thuyết trước|ly thuyet truoc|"
    r"đọc kỹ\b[^.,;\n]{0,40}\blý thuyết|doc ky\b[^.,;\n]{0,40}\bly thuyet|"
    r"theory[\s-]first|chỉ đọc|chi doc|"
    r"only\s+read|prefer\s+theory|read\s+theory\s+first"
    r")(?!\w)",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class PedagogyLintResult:
    """Output of deterministic pedagogy linting: fail-closed hard violations + soft advisories."""

    hard_violations: tuple[ConstraintViolationDTO, ...] = ()
    advisory_warnings: tuple[str, ...] = ()


def _safe_non_negative_int(value: Any) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return 0
    return max(0, parsed)


def _get_field(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _normalize_text(text: str) -> str:
    return unicodedata.normalize("NFC", text or "").lower()


def _normalize_content_tokens(text: str) -> frozenset[str]:
    """Lowercase, strip punctuation, keep tokens with len >= 2 outside VI/EN stopwords."""
    normalized = _normalize_text(text)
    return frozenset(
        tok for tok in _TOKEN_RE.findall(normalized) if len(tok) >= 2 and tok not in _STOPWORDS
    )


def _series_signature(title: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    normalized = _normalize_text(title)
    return (
        tuple(m.group(1) for m in _SERIES_LABEL_RE.finditer(normalized)),
        tuple(_DIGITS_RE.findall(normalized)),
    )


def _is_numbered_series_pair(
    signature_a: tuple[tuple[str, ...], tuple[str, ...]],
    signature_b: tuple[tuple[str, ...], tuple[str, ...]],
) -> bool:
    """Compare precomputed labels and digits for sequential task titles."""
    series_a, digits_a = signature_a
    series_b, digits_b = signature_b
    if series_a and series_b and series_a != series_b:
        return True
    if bool(series_a) != bool(series_b):
        return True

    return bool(digits_a and digits_b and digits_a != digits_b)


def _meets_token_coverage(
    needles: frozenset[str],
    haystack: frozenset[str],
    *,
    threshold: float = WEAKNESS_TOKEN_COVERAGE_THRESHOLD,
) -> bool:
    if not needles or not haystack:
        return False
    return (len(needles & haystack) / len(needles)) >= threshold


def _has_explicit_hands_on_preference(memory_items: Sequence[Any]) -> bool:
    found_hands_on = False
    for item in memory_items:
        category = str(_get_field(item, "category", "") or "").strip().upper()
        if category != "PREFERENCE":
            continue
        status = str(_get_field(item, "status", "CONFIRMED") or "CONFIRMED").strip().upper()
        if status != "CONFIRMED":
            continue
        mem_key = str(_get_field(item, "memory_key", "") or "").strip()
        mem_val = str(_get_field(item, "memory_value", "") or "").strip()
        combined = _normalize_text(f"{mem_key} {mem_val}")
        if not combined.strip():
            continue
        if _THEORY_PREFERENCE_EXCLUSION_RE.search(combined):
            return False
        if _HANDS_ON_PREFERENCE_RE.search(combined):
            found_hands_on = True
    return found_hands_on


def lint_milestone_pedagogy(
    milestones: Sequence[dict[str, Any]],
    *,
    user_target_commitment_minutes: int | None = None,
    generation_strategy: str = "FULL_SCOPE",
) -> PedagogyLintResult:
    """Run deterministic pedagogy checks on AI-generated milestones before persistence.

    Rules:
      1. `MILESTONE_PACING_SKEW` (only when `len(milestones) >= 4` and `total_effort > 0`):
         - Single milestone effort > 65% of total -> hard violation (triggers self-correction retry).
         - Single milestone effort > 50% and <= 65% of total -> soft advisory only (no retry).
      2. `MILESTONE_COMMITMENT_UNDER_UTILIZED` (SOFT ADVISORY ONLY, NEVER hard violation):
         - In `FULL_SCOPE` with `user_target_commitment_minutes >= 3600` (60h) and
           `total_effort / user_target_commitment_minutes < 0.50`, emit a non-blocking soft advisory
           (narrow goals MUST pass with 0 hard violations and 0 retries).
    """
    if not milestones:
        return PedagogyLintResult()

    efforts = [_safe_non_negative_int(m.get("estimated_effort_minutes")) for m in milestones]
    total_effort = sum(efforts)
    if total_effort <= 0:
        return PedagogyLintResult()

    hard_violations: list[ConstraintViolationDTO] = []
    advisories: list[str] = []

    if len(milestones) >= MILESTONE_PACING_SKEW_MIN_MILESTONES:
        for idx, (item, effort) in enumerate(zip(milestones, efforts, strict=True)):
            share = effort / total_effort
            seq = item.get("sequence_order") or (idx + 1)
            title = str(item.get("title", "") or f"Milestone #{seq}").strip()
            if share > MILESTONE_PACING_SKEW_HARD_THRESHOLD:
                hard_violations.append(
                    ConstraintViolationDTO(
                        task_index=idx,
                        field="estimated_effort_minutes",
                        rule_code="MILESTONE_PACING_SKEW",
                        expected_bound="Mỗi cột mốc chiếm <= 65% tổng nỗ lực lộ trình",
                        actual_value=f"{share:.0%} ({effort}/{total_effort} phút)",
                        suggested_fix=(
                            f"Cột mốc #{seq} ('{title}') đang chiếm {share:.0%} tổng thời lượng. "
                            "Hãy tách bớt nội dung hoặc phân bổ lại nỗ lực sang các cột mốc khác để cân bằng nhịp độ học."
                        ),
                    )
                )
            elif share > MILESTONE_PACING_SKEW_SOFT_THRESHOLD:
                advisories.append(
                    f"Cột mốc {seq} ('{title}') đang chiếm {share:.0%} tổng thời lượng học "
                    f"({effort}/{total_effort} phút). Bạn có thể cân nhắc chia bớt nội dung sang cột mốc khác để nhịp độ học đều hơn."
                )

    normalized_strategy = str(generation_strategy or "FULL_SCOPE").strip().upper()
    if (
        normalized_strategy == "FULL_SCOPE"
        and user_target_commitment_minutes is not None
        and user_target_commitment_minutes >= MILESTONE_COMMITMENT_MIN_BUDGET_MINUTES
        and (total_effort / user_target_commitment_minutes)
        < MILESTONE_COMMITMENT_UNDER_UTILIZED_RATIO
    ):
        ratio = total_effort / user_target_commitment_minutes
        advisories.append(
            f"Tổng thời lượng học dự kiến ({total_effort / 60:.1f} giờ = {total_effort} phút) "
            f"hiện chỉ dùng {ratio:.0%} quỹ thời gian cam kết ban đầu ({user_target_commitment_minutes / 60:.1f} giờ = "
            f"{user_target_commitment_minutes} phút). "
            "Nếu mục tiêu của bạn ngắn gọn thì mức này hoàn toàn bình thường; nếu muốn học sâu hơn, bạn có thể bổ sung thêm mong muốn rồi tạo lại lộ trình."
        )

    return PedagogyLintResult(
        hard_violations=tuple(hard_violations),
        advisory_warnings=tuple(advisories),
    )


def lint_task_pedagogy(
    tasks: Sequence[dict[str, Any]],
    milestones: Sequence[Milestone],
    *,
    memory_items: Sequence[Any] = (),
    concept_masteries: Sequence[Any] = (),
) -> PedagogyLintResult:
    """Run deterministic pedagogy checks on decomposed tasks.

    Rules:
      1. `NEAR_DUPLICATE_TASK` (Hard, capped at 3 violations)
      2. `VAGUE_COMPLETION_CRITERIA` (Hard, domain-agnostic zero-false-positive design)
      3. `WEAKNESS_NOT_COVERED` (Hard, scoped strictly to `milestones`)
      4. `PREFERENCE_MISMATCH` (Hard on explicit hands-on preference) vs
         `THEORY_HEAVY_BALANCE` (Soft advisory when no explicit hands-on preference)
    """
    hard_violations: list[ConstraintViolationDTO] = []
    advisory_warnings: list[str] = []

    dict_tasks: list[tuple[int, dict[str, Any]]] = [
        (idx, task) for idx, task in enumerate(tasks) if isinstance(task, dict)
    ]
    if not dict_tasks:
        return PedagogyLintResult()

    # ------------------------------------------------------------------
    # Rule 1: NEAR_DUPLICATE_TASK (Hard, max 3 violations)
    # ------------------------------------------------------------------
    title_entries: list[tuple[int, str, frozenset[str]]] = [
        (
            idx,
            str(task.get("title", "") or "").strip(),
            _normalize_content_tokens(str(task.get("title", "") or "")),
        )
        for idx, task in dict_tasks
    ]
    # Parse each title once; pairwise checks otherwise repeat Unicode regex scans.
    series_signatures = [_series_signature(title) for _, title, _ in title_entries]
    dup_count = 0
    for pos_a in range(len(title_entries)):
        if dup_count >= MAX_NEAR_DUPLICATE_VIOLATIONS:
            break
        idx_a, title_a, tokens_a = title_entries[pos_a]
        if len(tokens_a) < NEAR_DUPLICATE_MIN_SHARED_TOKENS:
            continue
        for pos_b in range(pos_a + 1, len(title_entries)):
            if dup_count >= MAX_NEAR_DUPLICATE_VIOLATIONS:
                break
            idx_b, title_b, tokens_b = title_entries[pos_b]
            if len(tokens_b) < NEAR_DUPLICATE_MIN_SHARED_TOKENS:
                continue
            if _is_numbered_series_pair(series_signatures[pos_a], series_signatures[pos_b]):
                continue
            intersection = tokens_a & tokens_b
            union = tokens_a | tokens_b
            if not union:
                continue
            jaccard = len(intersection) / len(union)
            is_exact_token_match = tokens_a == tokens_b and len(tokens_a) >= 2
            if is_exact_token_match or (
                jaccard >= NEAR_DUPLICATE_JACCARD_THRESHOLD
                and len(intersection) >= NEAR_DUPLICATE_MIN_SHARED_TOKENS
            ):
                dup_count += 1
                hard_violations.append(
                    ConstraintViolationDTO(
                        task_index=idx_b,
                        field="title",
                        rule_code="NEAR_DUPLICATE_TASK",
                        expected_bound="Các nhiệm vụ phải có nội dung phân biệt (token Jaccard < 0.75)",
                        actual_value=(
                            f"task[{idx_a}]='{title_a}' trùng gần với "
                            f"task[{idx_b}]='{title_b}' (Jaccard={jaccard:.2f})"
                        ),
                        suggested_fix=(
                            f"Gộp hoặc làm rõ sự khác biệt giữa nhiệm vụ #{idx_b} ('{title_b}') "
                            f"và nhiệm vụ #{idx_a} ('{title_a}'), hoặc đánh số chuỗi kế tiếp "
                            "(vd: Phần 1 / Phần 2) nếu là hai chặng nối tiếp nhau."
                        ),
                    )
                )

    # ------------------------------------------------------------------
    # Rule 2: VAGUE_COMPLETION_CRITERIA (Hard)
    # ------------------------------------------------------------------
    for idx, task in dict_tasks:
        raw_criteria = str(task.get("completion_criteria", "") or "").strip()
        title = str(task.get("title", "") or f"Task #{idx}").strip()
        norm_criteria = _normalize_text(raw_criteria)
        has_measurable_signal = bool(_MEASURABLE_CRITERIA_RE.search(norm_criteria))

        if len(raw_criteria) < MIN_MEASURABLE_CRITERIA_LENGTH or (
            len(raw_criteria) < MIN_COMPLETION_CRITERIA_LENGTH and not has_measurable_signal
        ):
            hard_violations.append(
                ConstraintViolationDTO(
                    task_index=idx,
                    field="completion_criteria",
                    rule_code="VAGUE_COMPLETION_CRITERIA",
                    expected_bound=(
                        f"Tiêu chí hoàn thành đo được với độ dài >= {MIN_COMPLETION_CRITERIA_LENGTH} ký tự"
                    ),
                    actual_value=f"'{raw_criteria}' ({len(raw_criteria)} ký tự)",
                    suggested_fix=(
                        f"Viết lại completion_criteria cho nhiệm vụ #{idx} ('{title}') "
                        "cụ thể và đo lường được (nêu rõ hành động/sản phẩm đầu ra hoặc mức đạt)."
                    ),
                )
            )
            continue

        if not has_measurable_signal and _VAGUE_CRITERIA_RE.search(norm_criteria):
            hard_violations.append(
                ConstraintViolationDTO(
                    task_index=idx,
                    field="completion_criteria",
                    rule_code="VAGUE_COMPLETION_CRITERIA",
                    expected_bound="Tiêu chí hoàn thành chứa hành động hoặc sản phẩm kiểm chứng được",
                    actual_value=f"'{raw_criteria}' (cụm từ thụ động/mơ hồ, thiếu đầu ra đo được)",
                    suggested_fix=(
                        f"Thay cụm từ thụ động trong completion_criteria của nhiệm vụ #{idx} ('{title}') "
                        "bằng đầu ra kiểm chứng được (vd: viết, giải, phân tích, so sánh, lập bảng, chạy test, hoàn thành bài tập)."
                    ),
                )
            )

    # ------------------------------------------------------------------
    # Rule 3: WEAKNESS_NOT_COVERED (Hard, scoped to current milestones)
    # ------------------------------------------------------------------
    if concept_masteries and milestones:
        milestone_token_sets: list[frozenset[str]] = []
        for milestone in milestones:
            milestone_text = " ".join(
                (
                    milestone.title,
                    milestone.description or "",
                    " ".join(milestone.required_concepts),
                    " ".join(milestone.unverified_concepts),
                    " ".join(milestone.learning_outcomes),
                )
            )
            m_tokens = _normalize_content_tokens(milestone_text)
            if m_tokens:
                milestone_token_sets.append(m_tokens)

        task_token_sets: list[frozenset[str]] = []
        for _, task in dict_tasks:
            raw_cids = task.get("concept_ids")
            cids_str = (
                " ".join(str(c) for c in raw_cids if c)
                if isinstance(raw_cids, Sequence) and not isinstance(raw_cids, (str, bytes))
                else ""
            )
            task_text = " ".join(
                (
                    str(task.get("title", "") or ""),
                    str(task.get("learning_objective", "") or ""),
                    str(task.get("completion_criteria", "") or ""),
                    str(task.get("concept_id", "") or ""),
                    cids_str,
                )
            )
            t_tokens = _normalize_content_tokens(task_text)
            if t_tokens:
                task_token_sets.append(t_tokens)

        seen_weak_labels: set[str] = set()
        for mastery in concept_masteries:
            raw_score = _get_field(mastery, "mastery_score", None)
            status = str(_get_field(mastery, "status", "") or "").strip().upper()
            score_val: float | None = None
            if raw_score is not None:
                try:
                    score_val = float(raw_score)
                except (TypeError, ValueError):
                    score_val = None

            is_weak = (
                score_val is not None and score_val < WEAKNESS_MASTERY_THRESHOLD
            ) or status == "NEEDS_REINFORCEMENT"
            if not is_weak:
                continue

            concept_name = str(_get_field(mastery, "concept_name", "") or "").strip()
            concept_id = str(
                _get_field(mastery, "concept_id", "")
                or _get_field(mastery, "concept_key", "")
                or ""
            ).strip()

            if concept_name.lower().startswith("milestone:"):
                concept_name = ""
            if concept_id.lower().startswith("milestone:"):
                concept_id = ""

            label = concept_name or concept_id
            if not label:
                continue

            dedup_key = _normalize_text(label)
            if dedup_key in seen_weak_labels:
                continue
            seen_weak_labels.add(dedup_key)

            candidate_token_sets: list[frozenset[str]] = []
            for raw_label in (concept_name, concept_id):
                if raw_label:
                    toks = _normalize_content_tokens(raw_label)
                    if toks and toks not in candidate_token_sets:
                        candidate_token_sets.append(toks)
            if not candidate_token_sets:
                continue

            in_milestone_scope = any(
                _meets_token_coverage(weak_tokens, m_tokens)
                for weak_tokens in candidate_token_sets
                for m_tokens in milestone_token_sets
            )
            if not in_milestone_scope:
                continue

            covered_by_task = any(
                _meets_token_coverage(weak_tokens, t_tokens)
                for weak_tokens in candidate_token_sets
                for t_tokens in task_token_sets
            )
            if not covered_by_task:
                hard_violations.append(
                    ConstraintViolationDTO(
                        task_index=None,
                        field="tasks",
                        rule_code="WEAKNESS_NOT_COVERED",
                        expected_bound=f"Ít nhất 1 nhiệm vụ củng cố khái niệm yếu '{label}'",
                        actual_value=f"0 nhiệm vụ bao phủ khái niệm yếu '{label}'",
                        suggested_fix=(
                            f"Thêm hoặc điều chỉnh ít nhất 1 nhiệm vụ thực hành/ôn tập nhằm củng cố "
                            f"trực tiếp khái niệm yếu '{label}' thuộc phạm vi cột mốc hiện tại."
                        ),
                    )
                )

    # ------------------------------------------------------------------
    # Rule 4: PREFERENCE_MISMATCH (Hard) vs THEORY_HEAVY_BALANCE (Soft)
    # ------------------------------------------------------------------
    total_tasks = len(dict_tasks)
    if total_tasks >= MIN_TASKS_FOR_BALANCE_CHECK:
        theory_count = 0
        active_count = 0
        for _, task in dict_tasks:
            task_type = str(task.get("task_type", "") or "").strip().upper()
            if task_type == "THEORY":
                theory_count += 1
            elif task_type in {"PRACTICE", "PROJECT"}:
                active_count += 1

        theory_share = theory_count / total_tasks
        active_share = active_count / total_tasks
        has_hands_on_pref = _has_explicit_hands_on_preference(memory_items)

        if has_hands_on_pref and active_share < HANDS_ON_MIN_ACTIVE_SHARE:
            hard_violations.append(
                ConstraintViolationDTO(
                    task_index=None,
                    field="task_type",
                    rule_code="PREFERENCE_MISMATCH",
                    expected_bound=(
                        ">= 30% nhiệm vụ loại PRACTICE/PROJECT phù hợp sở thích thực hành của người học"
                    ),
                    actual_value=(
                        f"{active_share:.0%} ({active_count}/{total_tasks} nhiệm vụ PRACTICE/PROJECT)"
                    ),
                    suggested_fix=(
                        "Người học đã xác nhận ưu tiên học thực hành (hands-on). "
                        "Hãy chuyển bớt nhiệm vụ THEORY sang PRACTICE hoặc PROJECT để tỷ lệ thực hành >= 30%."
                    ),
                )
            )
        elif not has_hands_on_pref and theory_share > THEORY_HEAVY_SOFT_THRESHOLD:
            advisory_warnings.append(
                f"Tỷ lệ bài học lý thuyết hiện chiếm {theory_share:.0%} ({theory_count}/{total_tasks} nhiệm vụ). "
                "Bạn có thể cân nhắc thêm bài thực hành hoặc ôn tập để cân bằng hơn nếu phù hợp với môn học."
            )

    return PedagogyLintResult(
        hard_violations=tuple(hard_violations),
        advisory_warnings=tuple(advisory_warnings),
    )
