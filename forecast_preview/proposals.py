"""Conservative, local candidate discovery; never a truth or likelihood model."""
from __future__ import annotations

import re
from .vendor.foresight_forecast import digest, veritas_observation

# Deliberately limited to explicit prospective language. Entire excerpts stay
# intact (including attribution, negation, modality and conditional qualifiers).
# A match is a suggestion to ask a question, not a finding of future fact.
FUTURE = re.compile(
    r"(?iu)\b(?:will|shall|expected|expects?|plans?|planned|scheduled|forecast(?:s|ed)?|"
    r"may|might|could|буде|будуть|будемо|очіку\w*|плану\w*|запланова\w*|"
    r"прогноз\w*|може|можуть|має відбутися|відбуд(?:еться|уться)|"
    r"поверн(?:еться|уться|уть)|відбудет\w*|будет|будут|ожида\w*)\b"
)
DATE = re.compile(
    r"(?iu)(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)|"
    r"\b\d{1,2}\s+(?:січня|лютого|березня|квітня|травня|червня|липня|серпня|"
    r"вересня|жовтня|листопада|грудня|January|February|March|April|May|June|July|"
    r"August|September|October|November|December)\b(?:\s+\d{4})?"
)
# Keep exact spans and do not quietly split commas or conditional clauses.
MAX_CANDIDATES = 8
MAX_EXCERPT = 450


def proposals(response, text, version):
    obs = veritas_observation(response, text, version)
    candidates = []
    # Line/paragraph boundaries plus sentence punctuation followed by whitespace.
    # Decimal points, URL punctuation and interior dots are preserved.
    for match in re.finditer(r"[^\n]+", text):
        line = match.group()
        start = 0
        for boundary in list(re.finditer(r"(?<=[.!?])\s+", line)) + [None]:
            end = boundary.start() if boundary is not None else len(line)
            raw = line[start:end]
            leading = len(raw) - len(raw.lstrip())
            quote = raw.strip()
            offset = match.start() + start + leading
            start = boundary.end() if boundary is not None else len(line)
            if not quote or len(quote) > MAX_EXCERPT or not FUTURE.search(quote):
                continue
            # A bounded excerpt is offered only for human review, never a
            # generated event conclusion. Preserve context by keeping full text.
            dates = DATE.findall(quote)
            item = {"quote": quote, "start": offset, "end": offset + len(quote),
                    "date_mentions": list(dict.fromkeys(dates)),
                    "kind": "prospective_language", "status": "UNREVIEWED"}
            item["id"] = digest(item)
            candidates.append(item)
            if len(candidates) >= MAX_CANDIDATES:
                break
        if len(candidates) >= MAX_CANDIDATES:
            break
    return {"diagnostic": obs, "candidates": candidates,
            "method": "explicit-prospective-language-v1",
            "probability_impact": None, "external_verification": False,
            "candidate_only": True, "production_authority": False}
