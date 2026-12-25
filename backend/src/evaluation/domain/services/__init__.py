import re
from collections.abc import Callable, Iterable, Sequence

_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_.-])(-?\d+(?:\.\d+)?)(?![A-Za-z0-9_])")
_ORDINAL_PREFIX_RE = re.compile(
    r"(?:bước|tuần|chặng|tầng|mốc|v|uc-)\s*$",
    re.IGNORECASE,
)
# "1. Xử lý…" is one sentence: a list marker never ends one.
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])(?<!^\d\.)(?<!\s\d\.)\s+(?=[^\W\d_]|[\"“]|\d\.\s)")
_STRUCTURAL_NUMBERS: frozenset[float] = frozenset({0.0, 1.0, 2.0, 3.0, 7.0, 100.0})

_JARGON_ENUM_REPLACEMENTS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?<![A-Za-z0-9_])NO_PRACTICE(?![A-Za-z0-9_])"), "chưa có phiên học thực hành"),
    (re.compile(r"(?<![A-Za-z0-9_])OVERDUE(?![A-Za-z0-9_])"), "nhiệm vụ quá hạn"),
    (re.compile(r"(?<![A-Za-z0-9_])LOW_ADHERENCE(?![A-Za-z0-9_])"), "tỷ lệ bám sát lịch còn thấp"),
    (re.compile(r"(?<![A-Za-z0-9_])PENDING_REMEDIATION(?![A-Za-z0-9_])"), "cần ôn tập củng cố"),
    (re.compile(r"(?<![A-Za-z0-9_])LOW_MASTERY(?![A-Za-z0-9_])"), "mức độ thành thạo còn thấp"),
    (re.compile(r"(?<![A-Za-z0-9_])NOVICE(?![A-Za-z0-9_])"), "Mới bắt đầu"),
    (re.compile(r"(?<![A-Za-z0-9_])DEVELOPING(?![A-Za-z0-9_])"), "Đang hình thành"),
    (re.compile(r"(?<![A-Za-z0-9_])PROFICIENT(?![A-Za-z0-9_])"), "Thành thạo"),
    (re.compile(r"(?<![A-Za-z0-9_])MASTERED(?![A-Za-z0-9_])"), "Làm chủ"),
    (re.compile(r"(?<![A-Za-z0-9_])AUTO_MET(?![A-Za-z0-9_])"), "đã đạt"),
    (re.compile(r"(?<![A-Za-z0-9_])AUTO_MISSED(?![A-Za-z0-9_])"), "chưa đạt"),
    (re.compile(r"(?<![A-Za-z0-9_])NEEDS_REVIEW(?![A-Za-z0-9_])"), "cần ôn tập thêm"),
    (re.compile(r"\bProve\s+Mode\b", re.IGNORECASE), "kiểm tra kiến thức"),
    (re.compile(r"\bDomino\s+Shift\b", re.IGNORECASE), "tự động dời lịch"),
    (re.compile(r"\s*\(\s*UC-\d+\s*\)", re.IGNORECASE), ""),
    (re.compile(r"\bUC-\d+\b", re.IGNORECASE), ""),
    (re.compile(r"\s*\(\s*(?:H-)?SRL\s*\)", re.IGNORECASE), ""),
    (re.compile(r"(?<=học tập)\s+\b(?:H-)?SRL\b", re.IGNORECASE), ""),
    (re.compile(r"\b(?:H-)?SRL\b", re.IGNORECASE), "tự điều chỉnh học tập"),
)
_UNIT_INTERVAL_FLOAT_RE = re.compile(r"(?<![A-Za-z0-9_.-])(0\.\d{3,4})(?:\s*%)?(?![A-Za-z0-9_])")


def _expand_allowed_numbers(allowed_numbers: Iterable[int | float]) -> set[float]:
    """Include both raw [0..1] ratios and their percentage equivalents (1 decimal & rounded int)."""
    allowed: set[float] = set(_STRUCTURAL_NUMBERS)
    for raw in allowed_numbers:
        val = float(raw)
        allowed.add(val)
        # A stored change of -12.9 is correctly phrased as "giảm 12.9%".
        allowed.add(abs(val))
        if 0.0 <= val <= 1.0:
            allowed.add(round(val * 100.0, 1))
            allowed.add(float(round(val * 100.0)))
    return allowed


def sanitize_technical_jargon(text: str) -> str:
    """Strip/translate accidental internal enum tokens, system jargon, and raw [0..1] floats."""
    if not text or not text.strip():
        return text
    cleaned = text
    for pattern, replacement in _JARGON_ENUM_REPLACEMENTS:
        cleaned = pattern.sub(replacement, cleaned)
    cleaned = _UNIT_INTERVAL_FLOAT_RE.sub(
        lambda m: f"{round(float(m.group(1)) * 100.0, 1)}%",
        cleaned,
    )
    cleaned = re.sub(r"\(\s*\)", "", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\s+([.,;:!?])", r"\1", cleaned)
    return cleaned.strip()


class QuantitativeFaithfulnessValidator:
    """Pure-Python validator ensuring Weekly Review / Prove Mode prose cites only computed numbers."""

    @staticmethod
    def sanitize_technical_jargon(text: str) -> str:
        """Strip/translate accidental internal enum tokens, system jargon, and raw [0..1] floats."""
        return sanitize_technical_jargon(text)

    @staticmethod
    def extract_claim_numbers(narrative: str) -> list[float]:
        """Extract quantitative claim numbers while ignoring structural ordinals (e.g. '1.', 'Bước 2')."""
        numbers: list[float] = []
        for match in _NUMBER_RE.finditer(narrative):
            start, end = match.span(1)
            prefix = narrative[max(0, start - 10) : start]
            suffix = narrative[end : min(len(narrative), end + 2)]
            if suffix.startswith(".") and (end + 1 == len(narrative) or narrative[end + 1] == " "):
                # List ordinal marker like "1. "
                continue
            if _ORDINAL_PREFIX_RE.search(prefix):
                continue
            numbers.append(float(match.group(1)))
        return numbers

    @classmethod
    def score_faithfulness(
        cls,
        narrative: str,
        allowed_numbers: Iterable[int | float],
    ) -> tuple[int, int]:
        """Return `(matched_claims, total_claims)` for numeric claims inside `narrative`."""
        allowed = _expand_allowed_numbers(allowed_numbers)
        claims = cls.extract_claim_numbers(narrative)
        if not claims:
            return 0, 0
        matched = sum(1 for val in claims if any(abs(val - ref) <= 1e-3 for ref in allowed))
        return matched, len(claims)

    @classmethod
    def compute_raw_faithfulness(
        cls,
        narratives: Sequence[str],
        allowed_numbers: Iterable[int | float],
    ) -> float:
        """Compute matched/total numeric claim ratio across all summary sections."""
        allowed_list = list(allowed_numbers)
        total_matched = 0
        total_claims = 0
        for text in narratives:
            matched, total = cls.score_faithfulness(text, allowed_list)
            total_matched += matched
            total_claims += total
        if total_claims == 0:
            return 1.0
        return round(total_matched / total_claims, 4)

    @classmethod
    def validate_or_sanitize(
        cls,
        narrative: str,
        allowed_numbers: Iterable[int | float],
        fallback_narrative: str,
    ) -> tuple[str, float]:
        """Return `(narrative, ratio)` if all claims are faithful, else `(fallback_narrative, 1.0)`."""
        matched, total = cls.score_faithfulness(narrative, allowed_numbers)
        if total == 0 or matched == total:
            return narrative, 1.0
        return fallback_narrative, 1.0

    @classmethod
    def keep_faithful_sentences(
        cls,
        narrative: str,
        allowed_numbers: Iterable[int | float],
        fallback_narrative: str,
        *,
        is_acceptable: Callable[[str], bool] = lambda _sentence: True,
    ) -> str:
        """Drop only the sentences that cite unknown numbers or are not acceptable.

        The first sentence carries the main point, so losing it brings the fallback back in front.
        """
        allowed = list(allowed_numbers)
        sentences = [s for s in _SENTENCE_SPLIT_RE.split(narrative.strip()) if s]
        keep: list[bool] = []
        for sentence in sentences:
            matched, total = cls.score_faithfulness(sentence, allowed)
            keep.append(matched == total and is_acceptable(sentence))
        kept = [s for s, ok in zip(sentences, keep, strict=True) if ok]
        if not kept:
            return fallback_narrative
        return " ".join(kept if keep[0] else [fallback_narrative, *kept])


__all__ = ["QuantitativeFaithfulnessValidator", "sanitize_technical_jargon"]
