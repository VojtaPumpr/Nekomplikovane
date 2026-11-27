"""Step 1 – few-shot index (train split only) and per-class retrieval (tech. spec chap. 5)."""

from __future__ import annotations

import re

from ..case import CaseInput
from ..extract.extractor import FewShotExample
from ..prep.segment import PHASE_POST, prepare_case
from .embedder import Embedder

_ROUTINE = re.compile(
    r"^(EPIKRÍZA:|Zákl\. ?dg|Dg\. souhrn|Epikríza:|BT \d|Lab\.:|MUDr\.|S pozdravem)", re.IGNORECASE
)


def postoperative_text(case: CaseInput, max_chars: int) -> str:
    """Excerpt of the postoperative course: discharge 'PRŮBĚH HOSPITALIZACE' + non-routine
    lines of postoperative documents (deduplicated, chronological), cut to ``max_chars``."""
    prepared = prepare_case(case)
    parts: list[str] = []
    for d in prepared.documents:
        if d.doc.doc_type == "INP.ZaverecnaZprava":
            m = re.search(r"PRŮBĚH HOSPITALIZACE:\s*(.*?)\n\s*\n", d.doc.content, re.S)
            if m:
                parts.append("Průběh (závěrečná zpráva): " + " ".join(m.group(1).split()))
    seen: set[str] = set()
    for d in prepared.documents:
        if d.phase != PHASE_POST or d.doc.doc_type == "INP.ZaverecnaZprava":
            continue
        day = d.doc.rel_time.display().split(" ")[0] if d.doc.rel_time else "?"
        for seg in d.segments:
            line = seg.text.strip()
            key = re.sub(r"\d+", "#", line)
            if len(line) < 20 or _ROUTINE.match(line) or key in seen:
                continue
            seen.add(key)
            parts.append(f"{day} {d.doc.doc_type}: {line}")
    text = "\n".join(parts)
    return text[:max_chars]


def rationale_from_label(grade: str, raw: str | None) -> str:
    """Deterministic rationale from the expert label description (``dindo_clavien_raw``)."""
    if grade == "none":
        return "Bez pooperačních komplikací; běžná pooperační péče se nepočítá."
    desc = (raw or "").split(" - ", 1)[-1].strip()
    return f"Stupeň {grade}: {desc}." if desc else f"Stupeň {grade}."


class FewShotRetriever:
    def __init__(self, index, embedder: Embedder, cfg: dict):
        self.index = index
        self.embedder = embedder
        fs = cfg.get("few_shot", {})
        self.per_class: list[str] = list(fs.get("per_class", []))
        self.top_k = int(fs.get("top_k_overall", 2))
        self.max_examples = int(fs.get("max_examples", 6))
        self.excerpt_chars = int(fs.get("excerpt_chars", 4500))

    def retrieve(self, case: CaseInput) -> list[FewShotExample]:
        query = self.embedder.embed(postoperative_text(case, self.excerpt_chars), kind="query")
        exclude = {case.case_id}
        chosen: list = []
        for grade in self.per_class:
            hits = self.index.query(query, k=1, grade=grade, exclude=exclude | {h.case_id for h in chosen})
            chosen.extend(hits)
        overall = self.index.query(query, k=self.top_k, exclude=exclude | {h.case_id for h in chosen})
        chosen = overall + chosen  # most similar first
        return [
            FewShotExample(case_id=h.case_id, grade=h.grade, excerpt=h.excerpt, rationale=h.rationale)
            for h in chosen[: self.max_examples]
        ]
