"""Evidence redaction. Applied before any text can leave the audit engine."""

import re
import unicodedata

MASK = "[REDACTED]"
_NUMBER_WORD = r"(?:zero|oh|one|two|three|four|five|six|seven|eight|nine|double|triple)"
_RULES = (
    re.compile(r"(?i)\b[\w.+-]+@[\w-]+\.[\w.-]+"),
    # The value following a credential keyword, even if alphabetic.
    # Group 1 is the keyword and connector, which is kept. (A look-behind cannot be variable width.)
    re.compile(r"(?i)(\b(?:otp|pin|cvv|cvc|password|passcode|mpin|code)\b\s*(?:is|:|=|-)\s*)\S+"),
    re.compile(rf"(?i)\b{_NUMBER_WORD}(?:[\s,.-]+{_NUMBER_WORD}){{2,}}\b"),
    re.compile(r"\d+(?:[\s,./-]+\d+)*"),  # every digit run, any Unicode script
)


def redact(text: str, limit: int = 160) -> str:
    text = unicodedata.normalize("NFKC", "".join(c for c in text if unicodedata.category(c) != "Cf"))
    for rule in _RULES:
        text = rule.sub(lambda m: (m.group(1) if m.re.groups else "") + MASK, text)
    text = "".join("#" if c.isnumeric() else c for c in text)  # numerics NFKC leaves behind
    return text if len(text) <= limit else text[: limit - 1] + "…"
