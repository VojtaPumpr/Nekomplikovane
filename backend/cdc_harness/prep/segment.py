"""Step 0 – text preparation and line segmentation (tech. spec chap. 4).

Segment IDs are ``D{nn}:L{line}``; lines are numbered on the ORIGINAL text, empty
lines consume a number but are not printed. The segment map (never shown to the LLM)
maps every segment to ``(document reference, start, end)`` in the original content.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..case import CaseDocument, CaseInput
from ..timeutil import RelTime

PHASE_PRE = "předoperační"
PHASE_OP = "operace"
PHASE_POST = "pooperační"
KEY_DOCUMENTS = ("OPE.Protokol", "INP.ZaverecnaZprava")


@dataclass(frozen=True, slots=True)
class Segment:
    segment_id: str
    doc_key: str  # D01, D02, ...
    doc_ref: str  # FHIR reference
    line_no: int
    start: int  # offset of the line in the original content
    end: int  # end offset (exclusive, without the newline / trailing CR)
    text: str


@dataclass(slots=True)
class PreparedDocument:
    key: str
    doc: CaseDocument
    phase: str
    segments: list[Segment]


@dataclass(slots=True)
class PreparedCase:
    case: CaseInput
    documents: list[PreparedDocument]
    segments: dict[str, Segment]
    empty_in_window: list[CaseDocument] = field(default_factory=list)
    out_of_window: list[CaseDocument] = field(default_factory=list)
    truncated: list[CaseDocument] = field(default_factory=list)
    missing_key_documents: list[str] = field(default_factory=list)

    def neighbors(self, segment_id: str, distance: int) -> list[Segment]:
        """Segments within ±distance lines in the same document (excluding itself)."""
        seg = self.segments.get(segment_id)
        if seg is None:
            return []
        out = []
        for d in range(1, distance + 1):
            for n in (seg.line_no - d, seg.line_no + d):
                other = self.segments.get(f"{seg.doc_key}:L{n}")
                if other is not None:
                    out.append(other)
        return out

    def doc_key_for(self, doc_ref: str) -> str | None:
        for d in self.documents:
            if d.doc.id == doc_ref:
                return d.key
        return None


def split_lines(content: str) -> list[tuple[int, int, int, str]]:
    """Return ``(line_no, start, end, text)`` for every line of the original content."""
    out = []
    pos = 0
    for n, raw in enumerate(content.split("\n"), start=1):
        text = raw[:-1] if raw.endswith("\r") else raw
        out.append((n, pos, pos + len(text), text))
        pos += len(raw) + 1
    return out


def _in_window(doc: CaseDocument, case: CaseInput) -> bool:
    t = doc.rel_time
    if t is None:
        return True
    if case.window_start and t.sort_key < case.window_start.sort_key:
        return False
    if case.window_end and t.sort_key > case.window_end.sort_key:
        return False
    return True


def _phase(doc: CaseDocument, op_start: RelTime | None) -> str:
    """Phase label by DAY, not by time of day: in the data, documents of the day of
    surgery often carry timestamps before ``op_start`` although they describe the
    postoperative state (see DECISIONS.md)."""
    if doc.doc_type == "OPE.Protokol":
        return PHASE_OP
    if op_start is None or doc.rel_time is None:
        return PHASE_POST
    return PHASE_PRE if doc.rel_time.day < op_start.day else PHASE_POST


def estimate_tokens(text: str) -> int:
    """Rough token estimate for Czech clinical text (no tokenizer download needed)."""
    return int(len(text) / 3.0) + 1


def _is_anesthesia_exam(doc: CaseDocument) -> bool:
    return "anesteziolog" in doc.content[:400].lower()


def prepare_case(case: CaseInput, max_prompt_tokens: int | None = None) -> PreparedCase:
    """Select, order and segment the documents of one case."""
    ordered = sorted(
        case.documents,
        key=lambda d: ((d.rel_time.sort_key if d.rel_time else (10**6, 0)), d.order),
    )
    selected: list[CaseDocument] = []
    empty: list[CaseDocument] = []
    out_of_window: list[CaseDocument] = []
    for doc in ordered:
        if not _in_window(doc, case):
            out_of_window.append(doc)
        elif not doc.has_text:
            empty.append(doc)
        else:
            selected.append(doc)

    truncated: list[CaseDocument] = []
    if max_prompt_tokens:
        total = sum(estimate_tokens(d.content) for d in selected)
        if total > max_prompt_tokens:
            for doc in list(selected):
                if total <= max_prompt_tokens:
                    break
                if _phase(doc, case.op_start) == PHASE_PRE and not _is_anesthesia_exam(doc):
                    selected.remove(doc)
                    truncated.append(doc)
                    total -= estimate_tokens(doc.content)

    present_types = {d.doc_type for d in selected}
    missing = [t for t in KEY_DOCUMENTS if t not in present_types]

    documents: list[PreparedDocument] = []
    segments: dict[str, Segment] = {}
    for i, doc in enumerate(selected, start=1):
        key = f"D{i:02d}"
        segs = []
        for n, start, end, text in split_lines(doc.content):
            seg = Segment(f"{key}:L{n}", key, doc.id, n, start, end, text)
            segs.append(seg)
            segments[seg.segment_id] = seg
        documents.append(PreparedDocument(key=key, doc=doc, phase=_phase(doc, case.op_start), segments=segs))
    return PreparedCase(
        case=case,
        documents=documents,
        segments=segments,
        empty_in_window=empty,
        out_of_window=out_of_window,
        truncated=truncated,
        missing_key_documents=missing,
    )


def render_document(pdoc: PreparedDocument) -> str:
    t = pdoc.doc.rel_time.display() if pdoc.doc.rel_time else "?"
    lines = [f"=== [{pdoc.key} | {t} | {pdoc.doc.doc_type} | {pdoc.phase}] ==="]
    for seg in pdoc.segments:
        if seg.text.strip():
            lines.append(f"[{seg.segment_id}] {seg.text}")
    return "\n".join(lines)


def render_documents(
    prepared: PreparedCase, phases: set[str] | None = None, keys: set[str] | None = None
) -> str:
    """Documents for a prompt; ``keys`` (D01, D02 …) limits them (segment IDs stay those of the full case)."""
    return "\n\n".join(
        render_document(d)
        for d in prepared.documents
        if (phases is None or d.phase in phases) and (keys is None or d.key in keys)
    )


def source_keys(prepared: PreparedCase, types: set[str] | None, postoperative_types: set[str] | None = None) -> set[str] | None:
    """Keys of documents usable as a source: of ``types``, or of ``postoperative_types`` written after
    the operation (e.g. the admission report of a transfer to ICU). ``None`` = no limit."""
    if types is None and postoperative_types is None:
        return None
    types, post = types or set(), postoperative_types or set()
    return {
        d.key for d in prepared.documents
        if d.doc.doc_type in types or (d.doc.doc_type in post and d.phase == PHASE_POST)
    }


def render_case_header(case: CaseInput) -> str:
    def fmt(t: RelTime | None) -> str:
        return t.display() if t else "neuvedeno"

    dg = " ".join(x for x in (case.diagnosis_code, case.diagnosis_text) if x) or "neuvedena"
    return "\n".join(
        [
            f"Případ: {case.case_id}",
            f"Operace: {case.operation_name or 'neuvedena'}",
            f"Začátek operace: {fmt(case.op_start)} (D+0 = den operace), konec: {fmt(case.op_end)}",
            f"Příjem: {fmt(case.admission)}, propuštění: {fmt(case.discharge)}",
            f"Diagnóza: {dg}",
            f"Sledované okno případu: {fmt(case.window_start)} až {fmt(case.window_end)}",
        ]
    )
