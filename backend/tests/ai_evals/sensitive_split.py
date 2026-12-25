"""Titles whose task must stay in one sitting, shared by the offline evaluation auditors.

Kept separate from the production `NonSplittableTaskClassifier` so the audit can still catch
a classifier regression. The "benchmark" rule follows the same product contract: only a
benchmark test/exam/evaluation/assessment is contiguous. A bare "benchmark" is also a noun
("CIS Benchmark" is a security standard) and may span several sessions.
"""

import re

SENSITIVE_SPLIT_RE = re.compile(
    r"(?:thi\s*thử|mock[\s-]*test|load[\s-]*test|stress[\s-]*test|kiểm\s*thử\s*(?:chịu\s*)?tải|"
    r"tải\s*cao|benchmark[\s-]+(?:test|exam|evaluation|assessment)|đối\s*chuẩn|"
    r"đánh\s*giá\s*tổng\s*hợp|kiểm\s*tra\s*cuối)",
    re.IGNORECASE,
)
