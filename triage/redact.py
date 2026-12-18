"""Mask sensitive strings before messages enter the pipeline."""
import re
from dataclasses import dataclass

_PATTERNS = (
    # Phone first: '+91' + 10 digits is also 12 digits and would otherwise be labelled Aadhaar.
    (re.compile(r"(?<![\w\d])(?:\+91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?!\d)"), "[PHONE]"),
    (re.compile(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)"), "[AADHAAR]"),
    (re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I), "[EMAIL]"),
)


@dataclass(frozen=True)
class RedactionResult:
    text: str
    found: bool


def redact(text: str) -> RedactionResult:
    found = False
    for pattern, replacement in _PATTERNS:
        text, count = pattern.subn(replacement, text)
        found |= count > 0
    return RedactionResult(text, found)
