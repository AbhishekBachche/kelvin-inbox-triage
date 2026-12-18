"""Extract identifiers without guessing missing digits."""
import re
from dataclasses import dataclass

_SR = re.compile(r"\bSR(?:\s*[-:]\s*|\s+)(\d+)\b", re.I)
_KH = re.compile(r"\bKH[ -]\d+\b", re.I)
_HINGLISH = re.compile(r"\b(?:bhaiya|mera|meri|mere|kab|aayega|aayegi|hoga|rahe|hain|batao|kal)\b", re.I)


@dataclass(frozen=True)
class Entities:
    ticket_id: str | None
    malformed: bool
    order_id: str | None
    language: str
    ambiguous: bool = False


def extract(text: str) -> Entities:
    matches = list(dict.fromkeys(m.group(1) for m in _SR.finditer(text)))
    valid = ["SR-" + digits for digits in matches if len(digits) == 5]
    malformed = any(len(digits) != 5 for digits in matches)
    order = _KH.search(text)
    return Entities(valid[0] if len(valid) == 1 else None, malformed,
                    order.group().upper() if order else None,
                    "hinglish" if _HINGLISH.search(text) else "en",
                    len(matches) > 1)
