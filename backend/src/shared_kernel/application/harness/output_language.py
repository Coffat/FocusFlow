"""Select a response language without interpolating learner text into system prompts."""

import re
import unicodedata

OUTPUT_LANGUAGE_RULE = (
    "Use output_language for all learner-facing text. For match_goal, use the "
    "language of the learner's goal or milestone, defaulting to Vietnamese if unclear. "
    "Preserve JSON keys, enum values, identifiers and technical names."
)


def localized_instruction(instruction: str, title: str, description: str = "") -> str:
    # An ambiguous title (e.g. "SQL") may have a more informative description.
    language = "match_goal"
    for text in (title, description):
        normalized = unicodedata.normalize("NFC", text or "").casefold()
        if re.search(r"[ăâđêôơưạ-ỹ]|\b(hoc|toi muon|co ban|lap trinh)\b", normalized):
            language = "vi"
            break
        if re.search(
            r"\b(learn|study|master|build|understand|prepare|the|for|from|to|with|in|and|improve|basics|beginner|fundamentals)\b",
            normalized,
        ):
            language = "en"
            break
    return f"{instruction}\n[output_language={language}]"


def is_vietnamese_content(*texts: str) -> bool:
    """Detect the language of already generated content, defaulting to Vietnamese."""
    joined = " ".join(text for text in texts if text).strip()
    decomposed = unicodedata.normalize("NFD", joined).casefold()
    return not joined or "đ" in decomposed or any(map(unicodedata.combining, decomposed))
