"""Split a References/Bibliography section into individual entries."""

from __future__ import annotations

import re

from app.nlp.sections import Paragraph

_NUMBERED = re.compile(r"(?:^|\s)\[(\d{1,3})\]\s+")
_LISTED = re.compile(r"(?m)^\s*(\d{1,3})[.)]\s+(?=[A-Z])")


def split_references(paragraphs: list[Paragraph]) -> list[str]:
    body = [p.text for p in paragraphs if p.section == "References" and not p.is_heading]
    if not body:
        return []
    blob = "\n\n".join(body)
    entries: list[str]
    if len(_NUMBERED.findall(blob)) >= 2:
        parts = _NUMBERED.split(blob)
        # split() with one capture group yields [pre, num, text, num, text...]
        entries = [parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)]
    elif len(_LISTED.findall(blob)) >= 2:
        parts = _LISTED.split(blob)
        entries = [parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)]
    else:
        entries = [b.strip() for b in body]
        if len(entries) == 1:  # one blob: break on "Surname, I." style starts after a sentence end
            entries = [e.strip() for e in re.split(r"(?<=[.\d])\s+(?=[A-Z][a-z]+,\s+[A-Z]\.)", entries[0])]
    entries = [re.sub(r"\s+", " ", e) for e in entries]
    return [e for e in entries if len(e) >= 15]
