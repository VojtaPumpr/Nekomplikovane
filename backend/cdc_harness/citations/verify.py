"""Step 3 – citation verification (tech. spec chap. 7).

The LLM returns ``segment_id`` + a verbatim quote. The harness finds the quote in the
original text and returns offsets; the LLM never computes positions.
Order: exact -> normalized (whitespace, case) -> fuzzy (rapidfuzz partial ratio),
first in the cited line, then in neighbouring lines (±N, line-wrap tolerance).
If that fails (the model often gets the line number wrong), the quote is searched in the
whole cited document, exact/normalized only (no fuzzy), nearest line to the cited one first.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from rapidfuzz import fuzz

from ..prep.segment import PreparedCase, Segment

MATCH_EXACT = "exact"
MATCH_NORMALIZED = "normalized"
MATCH_FUZZY = "fuzzy"
MATCH_NOT_FOUND = "not_found"

_SEG_PREFIX = re.compile(r"^\s*\[?D\d+:L\d+\]?\s*")
_QUOTE_CHARS = "\"'„“”‚‘’«»"


@dataclass(slots=True)
class VerifiedQuote:
    segment_id: str  # segment where the quote was actually found
    doc_ref: str
    start: int  # offsets in the ORIGINAL document content
    end: int
    quote_verbatim: str  # == content[start:end]
    match: str


def clean_quote(quote: str) -> str:
    q = _SEG_PREFIX.sub("", quote or "").strip()
    q = q.strip(_QUOTE_CHARS).strip()
    if q.endswith("…") or q.endswith("..."):
        q = q.rstrip(".…").rstrip()
    if q.startswith("…") or q.startswith("..."):
        q = q.lstrip(".…").lstrip()
    return q


def _normalize_with_map(text: str) -> tuple[str, list[int]]:
    """Lowercase + collapse whitespace; ``idx[i]`` = original index of normalized char i."""
    out: list[str] = []
    idx: list[int] = []
    prev_space = False
    for i, ch in enumerate(text):
        if ch.isspace():
            if prev_space or not out:
                continue
            out.append(" ")
            idx.append(i)
            prev_space = True
            continue
        prev_space = False
        for lc in ch.lower():
            out.append(lc)
            idx.append(i)
    if out and out[-1] == " ":
        out.pop()
        idx.pop()
    return "".join(out), idx


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _match_in_segment(seg: Segment, quote: str, fuzzy_threshold: float) -> tuple[int, int, str] | None:
    text = seg.text
    if not text.strip() or not quote:
        return None
    pos = text.find(quote)
    if pos >= 0:
        return pos, pos + len(quote), MATCH_EXACT
    norm_text, idx = _normalize_with_map(text)
    norm_quote, _ = _normalize_with_map(quote)
    if norm_quote:
        pos = norm_text.find(norm_quote)
        if pos >= 0:
            start = idx[pos]
            end = idx[pos + len(norm_quote) - 1] + 1
            return start, end, MATCH_NORMALIZED
    if len(norm_quote) < 8:  # fuzzy matching of very short quotes is meaningless
        return None
    alignment = fuzz.partial_ratio_alignment(norm_quote, norm_text)
    if alignment is None or alignment.score < fuzzy_threshold:
        return None
    if alignment.dest_end <= alignment.dest_start:
        return None
    start = idx[alignment.dest_start]
    end = idx[alignment.dest_end - 1] + 1
    start, end = _trim(text, start, end)
    if end <= start:
        return None
    return start, end, MATCH_FUZZY


_SEG_ID = re.compile(r"^(D\d+):L(\d+)$")


def _match_in_document(prepared: PreparedCase, segment_id: str, quote: str) -> tuple[Segment, tuple[int, int, str]] | None:
    """Fallback: exact/normalized match anywhere in the cited document, nearest line first."""
    m = _SEG_ID.match(segment_id)
    if m is None:
        return None
    doc_key, line_no = m.group(1), int(m.group(2))
    segs = sorted(
        (s for s in prepared.segments.values() if s.doc_key == doc_key),
        key=lambda s: (abs(s.line_no - line_no), s.line_no),
    )
    for cand in segs:
        found = _match_in_segment(cand, quote, fuzzy_threshold=101)  # >100 = fuzzy disabled
        if found is not None and found[2] in (MATCH_EXACT, MATCH_NORMALIZED):
            return cand, found
    return None


def verify_quote(
    prepared: PreparedCase,
    segment_id: str | None,
    quote: str | None,
    fuzzy_threshold: float = 90,
    neighbor_lines: int = 1,
) -> VerifiedQuote | None:
    """Locate ``quote`` in segment ``segment_id`` (or neighbours); None if not verifiable."""
    if not segment_id or not quote:
        return None
    sid = segment_id.strip().strip("[]")
    q = clean_quote(quote)
    if not q:
        return None
    best: tuple[Segment, tuple[int, int, str]] | None = None
    seg = prepared.segments.get(sid)
    if seg is not None:
        candidates = [seg] + prepared.neighbors(seg.segment_id, neighbor_lines)
        rank = {MATCH_EXACT: 0, MATCH_NORMALIZED: 1, MATCH_FUZZY: 2}
        for cand in candidates:
            found = _match_in_segment(cand, q, fuzzy_threshold)
            if found is None:
                continue
            if best is None or rank[found[2]] < rank[best[1][2]]:
                best = (cand, found)
            if found[2] == MATCH_EXACT:
                break
    if best is None:
        best = _match_in_document(prepared, sid, q)
    if best is None:
        return None
    cand, (s, e, match) = best
    doc = prepared.case.document(cand.doc_ref)
    assert doc is not None
    start = cand.start + s
    end = cand.start + e
    return VerifiedQuote(
        segment_id=cand.segment_id,
        doc_ref=cand.doc_ref,
        start=start,
        end=end,
        quote_verbatim=doc.content[start:end],
        match=match,
    )
