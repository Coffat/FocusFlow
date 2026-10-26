"""Pure-Python incremental streaming parser for Step 3 Milestone JSON output.

Extracts each complete milestone JSON object inside `"milestones": [ ... ]` (or a
top-level JSON array) the instant its closing `}` arrives, handling arbitrary chunk
boundaries, markdown code fences, escaped quotes/backslashes, nested objects/arrays,
and UTF-8 Vietnamese text with zero external dependencies.
"""

from __future__ import annotations

import json
from typing import Any


class IncrementalMilestoneStreamParser:
    """Single-pass streaming state machine extracting milestone objects as they complete."""

    _STATE_SEEK = 0
    _STATE_IN_ARRAY = 1
    _STATE_DONE = 2

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._state: int = self._STATE_SEEK
        self._raw_chunks: list[str] = []

        # Shared string/escape tracking
        self._in_string: bool = False
        self._escape: bool = False

        # SEEK state tracking
        self._root_obj_depth: int = 0
        self._root_arr_depth: int = 0
        self._capturing_key: bool = False
        self._key_chars: list[str] = []
        self._pending_key: str | None = None
        self._after_colon: bool = False

        # IN_ARRAY state tracking
        self._obj_depth: int = 0
        self._obj_chars: list[str] = []
        self._emitted_count: int = 0

    @property
    def raw_text(self) -> str:
        return "".join(self._raw_chunks)

    @property
    def emitted_count(self) -> int:
        return self._emitted_count

    def feed(self, delta: str) -> list[dict[str, Any]]:
        """Consume a text delta and return any newly completed milestone dicts."""
        if not delta:
            return []
        self._raw_chunks.append(delta)
        emitted: list[dict[str, Any]] = []

        for ch in delta:
            if self._state == self._STATE_DONE:
                continue

            if self._state == self._STATE_SEEK:
                self._consume_seek(ch)
            elif self._state == self._STATE_IN_ARRAY:
                item = self._consume_in_array(ch)
                if item is not None:
                    self._emitted_count += 1
                    emitted.append(item)

        return emitted

    def _consume_seek(self, ch: str) -> None:
        if self._in_string:
            if self._capturing_key:
                self._key_chars.append(ch)
            if self._escape:
                self._escape = False
                return
            if ch == "\\":
                self._escape = True
                return
            if ch == '"':
                self._in_string = False
                if self._capturing_key:
                    self._capturing_key = False
                    raw_key_json = '"' + "".join(self._key_chars)
                    self._key_chars = []
                    try:
                        decoded = json.loads(raw_key_json)
                        self._pending_key = decoded if isinstance(decoded, str) else None
                    except json.JSONDecodeError:
                        self._pending_key = None
            return

        # Outside string in SEEK state
        if ch == '"':
            if self._root_obj_depth == 0 and self._root_arr_depth == 0:
                # Ignore stray quotes before JSON root starts (e.g., prose/fences)
                return
            self._in_string = True
            self._escape = False
            if self._root_obj_depth == 1 and self._root_arr_depth == 0 and not self._after_colon:
                self._capturing_key = True
                self._key_chars = []
            else:
                self._capturing_key = False
            return

        if ch == "{":
            if self._root_obj_depth == 0 and self._root_arr_depth == 0:
                self._root_obj_depth = 1
                self._pending_key = None
                self._after_colon = False
            else:
                self._root_obj_depth += 1
            return

        if ch == "}":
            if self._root_obj_depth > 0:
                self._root_obj_depth -= 1
                if self._root_obj_depth == 1 and self._root_arr_depth == 0:
                    self._pending_key = None
                    self._after_colon = False
            return

        if ch == "[":
            if self._root_obj_depth == 0 and self._root_arr_depth == 0:
                # Root-level JSON array fallback
                self._state = self._STATE_IN_ARRAY
                self._obj_depth = 0
                self._obj_chars = []
                return
            if (
                self._root_obj_depth == 1
                and self._root_arr_depth == 0
                and self._after_colon
                and self._pending_key == "milestones"
            ):
                self._state = self._STATE_IN_ARRAY
                self._obj_depth = 0
                self._obj_chars = []
                return
            self._root_arr_depth += 1
            return

        if ch == "]":
            if self._root_arr_depth > 0:
                self._root_arr_depth -= 1
            return

        if self._root_obj_depth == 1 and self._root_arr_depth == 0:
            if ch == ":":
                self._after_colon = True
            elif ch == ",":
                self._after_colon = False
                self._pending_key = None

    def _consume_in_array(self, ch: str) -> dict[str, Any] | None:
        if self._obj_depth == 0:
            if ch == "{":
                self._obj_depth = 1
                self._obj_chars = ["{"]
                self._in_string = False
                self._escape = False
            elif ch == "]":
                self._state = self._STATE_DONE
            return None

        self._obj_chars.append(ch)

        if self._in_string:
            if self._escape:
                self._escape = False
                return None
            if ch == "\\":
                self._escape = True
                return None
            if ch == '"':
                self._in_string = False
            return None

        if ch == '"':
            self._in_string = True
            self._escape = False
            return None

        if ch == "{":
            self._obj_depth += 1
            return None

        if ch == "}":
            self._obj_depth -= 1
            if self._obj_depth == 0:
                candidate_raw = "".join(self._obj_chars)
                self._obj_chars = []
                try:
                    parsed = json.loads(candidate_raw)
                except json.JSONDecodeError:
                    return None
                if isinstance(parsed, dict):
                    return parsed
        return None
