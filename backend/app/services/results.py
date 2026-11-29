"""Views over stored analysis results + physician review actions (role-aware)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from cdc_harness.case import CaseInput
from cdc_harness.models import GRADE_ORDER, AnalysisResult, Citation
from cdc_harness.models import ComplicationResult as AiComplication

from ..api import schemas as s
from .clinical import ClinicalService, doc_type_label

VISIBLE_FOR_PATIENT = {"confirmed", "regraded"}
# physician feedback on single citations (does not change the complication's status)
CITATION_ACTIONS = {"remove_citation", "restore_citation"}


def res_encounter(res: AnalysisResult) -> str:
    return (res.encounter_id or "").removeprefix("Encounter/")


def complication_key(analysis_id: str, cid: str) -> str:
    return f"{analysis_id}.{cid}"


def split_key(key: str) -> tuple[str, str]:
    analysis_id, _, cid = key.rpartition(".")
    return analysis_id, cid


def max_grade(grades) -> str | None:
    grades = [g for g in grades if g in GRADE_ORDER]
    return max(grades, key=lambda g: GRADE_ORDER[g]) if grades else None


def _parse_ts(ts: str) -> datetime:
    return datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)


class ResultsService:
    def __init__(self, app_repo, clinical: ClinicalService, undo_window_minutes: int = 10):
        self.app = app_repo
        self.clinical = clinical
        self.undo_window = timedelta(minutes=undo_window_minutes)
        self._cache: dict[tuple[str, int], AnalysisResult] = {}

    # ---- results
    def result(self, eid: str) -> AnalysisResult | None:
        raw = self.app.latest_result(eid)
        if raw is None:
            return None
        key = (eid, len(self.app.list_results(eid)))
        if key not in self._cache:
            self._cache[key] = AnalysisResult.model_validate(raw)
        return self._cache[key]

    def analysis_info(self, eid: str) -> s.AnalysisInfo:
        res = self.result(eid)
        jobs = self.app.list_jobs(eid)
        last = jobs[-1] if jobs else None
        if last and last["status"] in ("queued", "running"):
            return s.AnalysisInfo(state=last["status"], job_id=last["id"], analysis_id=res.analysis_id if res else None)
        if last and last["status"] == "failed" and (res is None or last.get("created_at", "") > res.created_at):
            return s.AnalysisInfo(state="failed", job_id=last["id"], error=last.get("error"))
        if res is None:
            return s.AnalysisInfo(state="none")
        return s.AnalysisInfo(
            state="done",
            analysis_id=res.analysis_id,
            job_id=last["id"] if last else None,
            created_at=res.created_at,
            model=res.version.model,
            prompt=res.version.prompt,
            grade=res.grade,
            confidence_level=res.confidence.level,
            grade_candidates=list(res.candidates) if res.grade == "not_assigned" else [],
            warnings=sorted({w.code for w in res.warnings}),
            warning_details=[
                s.AnalysisWarningInfo(code=w.code, severity=w.severity, message=w.message) for w in res.warnings
            ],
        )

    # ---- quotes
    def quote(self, case: CaseInput, cit: Citation | None) -> s.Quote | None:
        if cit is None:
            return None
        return s.Quote(
            citation_id=cit.id,
            text=cit.quote,
            document_id=cit.document_reference_id.split("/", 1)[1],
            document_type=cit.document_type,
            day=cit.day,
            relative_time=cit.relative_time,
            start=cit.start,
            end=cit.end,
        )

    # ---- review folding
    def _effective_actions(self, key: str) -> tuple[list[dict], list[dict]]:
        """Returns (all actions, effective stack after applying undos)."""
        actions = self.app.list_review_actions(complication_id=key)
        stack: list[dict] = []
        for a in actions:
            if a["action"] == "undo":
                if stack:
                    stack.pop()
            else:
                stack.append(a)
        return actions, stack

    def removed_spans(self, eid: str) -> dict[tuple[str, int, int], dict]:
        """Citation spans the physician removed in this hospitalization: ``(document_id, start, end)`` → action.

        Keyed by the position in the original text (not by analysis), so a removal also applies to
        a later re-analysis that cites the same words. Undo and restore are respected.
        """
        stacks: dict[str, list[dict]] = {}
        for a in self.app.list_review_actions(encounter_id=eid):
            st = stacks.setdefault(a["complication_id"], [])
            if a["action"] == "undo":
                if st:
                    st.pop()
            else:
                st.append(a)
        spans: dict[tuple[str, int, int], dict] = {}
        for a in sorted((a for st in stacks.values() for a in st), key=lambda a: a["created_at"]):
            if a["action"] not in CITATION_ACTIONS or a.get("document_id") is None:
                continue
            span = (a["document_id"], int(a["start"]), int(a["end"]))
            if a["action"] == "remove_citation":
                spans[span] = a
            else:
                spans.pop(span, None)
        return spans

    def complication_view(self, res: AnalysisResult, comp: AiComplication, case: CaseInput) -> s.Complication:
        key = complication_key(res.analysis_id, comp.id)
        actions, stack = self._effective_actions(key)
        status = comp.status
        grade = comp.grade_candidates[0] if comp.certainty == "certain" and len(comp.grade_candidates) == 1 else None
        candidates = list(comp.grade_candidates)
        certainty = comp.certainty
        grade_stack = [a for a in stack if a["action"] not in CITATION_ACTIONS]
        revoked = False
        if grade_stack and grade_stack[-1]["action"] in ("confirm", "regrade"):
            # citations changed after the physician's confirmation -> the confirmation no longer
            # covers what is shown: back to the AI proposal until confirmed again
            decided_at = stack.index(grade_stack[-1])
            revoked = any(a["action"] in CITATION_ACTIONS for a in stack[decided_at + 1:])
        if grade_stack and not revoked:
            last = grade_stack[-1]
            if last["action"] == "confirm":
                status, grade = "confirmed", last.get("grade") or max_grade(comp.grade_candidates)
                candidates, certainty = [grade], "certain"
            elif last["action"] == "regrade":
                status, grade = "regraded", last["grade"]
                candidates, certainty = [grade], "certain"
            elif last["action"] == "reject":
                status = "rejected"
        users = {}
        history = [
            s.HistoryEntry(
                at=res.created_at,
                actor=f"AI ({res.version.model}, prompt {res.version.prompt}, pravidla {res.version.rules})",
                action="ai_proposal",
                grade="/".join(comp.grade_candidates),
                detail=f"{'jistá' if comp.certainty == 'certain' else 'suspektní'} komplikace, shoda běhů {comp.support:.0%}",
            )
        ]
        for a in actions:
            if a["user_id"] not in users:
                u = self.app.get_user(a["user_id"])
                users[a["user_id"]] = u["display_name"] if u else a["user_id"]
            history.append(
                s.HistoryEntry(
                    at=a["created_at"], actor=users[a["user_id"]], action=a["action"], grade=a.get("grade"),
                    reason_code=a.get("reason_code"), reason_text=a.get("reason_text"),
                    detail=f"citace „{a['quote_text']}“" if a.get("quote_text") else None,
                )
            )
        can_undo = bool(stack) and datetime.now(timezone.utc) - _parse_ts(stack[-1]["created_at"]) <= self.undo_window
        cit = {c.id: c for c in res.citations}
        removed = self.removed_spans(res_encounter(res))
        removed_quotes: list[s.Quote] = []

        def kept(items) -> list[s.Quote]:
            out = []
            for q in (self.quote(case, cit.get(x.citation_id)) for x in items):
                if q is None:
                    continue
                if (q.document_id, q.start, q.end) in removed:
                    if all(r.citation_id != q.citation_id for r in removed_quotes):
                        removed_quotes.append(q)
                else:
                    out.append(q)
            return out

        complication_quotes = kept(comp.complication_quotes)
        intervention_quotes = kept(comp.intervention_quotes)
        # "Den" = the day of the documents the complication is cited from (its earliest citation),
        # not the model's onset_day, which may differ from where the quotes are (e.g. "od včera"
        # written the next day, or quotes merged from several runs). onset_day only without citations.
        quote_days = [q.day for q in complication_quotes if q.day is not None] or [
            q.day for q in intervention_quotes if q.day is not None
        ]
        return s.Complication(
            id=key,
            analysis_id=res.analysis_id,
            day=min(quote_days) if quote_days else comp.onset_day,
            description=comp.description,
            complication_quotes=complication_quotes,
            intervention_quotes=intervention_quotes,
            removed_quotes=removed_quotes,
            ai_grade_candidates=list(comp.grade_candidates),
            grade=grade,
            grade_candidates=candidates,
            certainty=certainty,
            status=status,
            support=comp.support,
            can_undo=can_undo,
            history=history,
            confirmation_revoked=revoked,
        )

    def complications(self, eid: str, role: str) -> tuple[list[s.Complication], list[s.Complication]]:
        res = self.result(eid)
        case = self.clinical.case(eid)
        if res is None or case is None:
            return [], []
        views = [self.complication_view(res, c, case) for c in res.complications]
        active = [v for v in views if v.status != "rejected"]
        rejected = [v for v in views if v.status == "rejected"]
        if role == "patient":
            active = [v for v in active if v.status in VISIBLE_FOR_PATIENT]
            rejected = []
            for v in active:
                v.history = []
                v.removed_quotes = []
        active.sort(key=lambda v: (v.day, v.id))
        return active, rejected

    def overall_grade(self, eid: str, role: str) -> s.OverallGrade:
        info = self.analysis_info(eid)
        if info.state in ("queued", "running"):
            return s.OverallGrade(tone="running")
        if info.state != "done":
            return s.OverallGrade(tone="unavailable")
        active, _ = self.complications(eid, role)
        if role == "patient":
            all_active, _ = self.complications(eid, "doctor")
            pending = [c for c in all_active if c.status not in VISIBLE_FOR_PATIENT]
            if not active and pending:
                return s.OverallGrade(tone="pending_review")
        if not active:
            return s.OverallGrade(tone="none")
        certain = [c.grade for c in active if c.certainty == "certain" and c.grade]
        suspected = [max_grade(c.grade_candidates) for c in active if c.certainty != "certain"]
        g_certain = max_grade(certain)
        g_susp = max_grade(suspected)
        if g_certain and (not g_susp or GRADE_ORDER[g_susp] <= GRADE_ORDER[g_certain]):
            return s.OverallGrade(tone="certain", grade=g_certain)
        return s.OverallGrade(tone="suspected", grade=g_certain, suspected_grade=g_susp)

    # ---- timeline
    def timeline(self, eid: str, role: str) -> s.TimelineResponse | None:
        case = self.clinical.case(eid)
        if case is None:
            return None
        enc = self.clinical.encounter(eid) or {}
        active, _ = self.complications(eid, role)
        res = self.result(eid)
        summaries = {d.day: d.summary for d in (res.day_summaries if res else [])}
        adm = case.admission.day if case.admission else None
        op = case.op_start.day if case.op_start else None
        dis = case.discharge.day if case.discharge else None
        days: dict[int, list[str]] = {}
        for d in case.documents:
            if d.day is None:
                continue
            if case.window_start and d.day < min(case.window_start.day, adm if adm is not None else 0) - 60:
                continue
            days.setdefault(d.day, [])
            label = doc_type_label(d.doc_type)
            if label not in days[d.day]:
                days[d.day].append(label)
        for marker in (adm, op, dis):
            if marker is not None:
                days.setdefault(marker, [])
        by_day: dict[int, list[s.Complication]] = {}
        # later days of a complication: every day with one of its citations (evidence or treatment)
        course: dict[int, list[tuple[s.Complication, str]]] = {}
        for c in active:
            by_day.setdefault(c.day, []).append(c)
            days.setdefault(c.day, [])
            for q in [*c.complication_quotes, *c.intervention_quotes]:
                if q.day is not None and q.day > c.day:
                    course.setdefault(q.day, []).append((c, q.text))
                    days.setdefault(q.day, [])
        out = []
        for day in sorted(days):
            comps = by_day.get(day, [])
            tone = None
            quote = None
            in_course = False
            if comps:
                tone = "certain" if any(c.certainty == "certain" for c in comps) else "suspected"
                worst = max(comps, key=lambda c: GRADE_ORDER.get(max_grade(c.grade_candidates) or "I", 0))
                quote = worst.complication_quotes[0].text if worst.complication_quotes else worst.description
            elif day in course:
                ongoing = course[day]
                comps = list({c.id: c for c, _ in ongoing}.values())  # pydantic models are not hashable
                tone = "certain" if any(c.certainty == "certain" for c in comps) else "suspected"
                quote = ongoing[0][1]
                in_course = True
            section = "hospital"
            if adm is not None and day < adm:
                section = "before_admission"
            elif dis is not None and day > dis:
                section = "after_discharge"
            ai_summary = summaries.get(day)
            out.append(
                s.TimelineDay(
                    day=day, section=section, document_types=days[day], is_admission=day == adm, is_operation=day == op,
                    is_discharge=day == dis, complication_tone=tone, complication_ids=[c.id for c in comps],
                    complication_quote=quote, complication_course=in_course, summary=ai_summary or (" · ".join(days[day]) or None),
                    summary_source="ai" if ai_summary else "documents",
                )
            )
        period = enc.get("period") or {}
        return s.TimelineResponse(
            encounter_id=eid, admission_day=adm, operation_day=op, discharge_day=dis,
            period_start=period.get("start"), period_end=self.clinical.period_end(eid), days=out,
            op_date=self.clinical.op_date(eid),
        )

    # ---- documents and highlights
    def highlights(self, eid: str, role: str) -> dict[str, list[s.Highlight]]:
        """Highlights per document id (complication quotes background, interventions underline)."""
        out: dict[str, list[s.Highlight]] = {}
        active, _ = self.complications(eid, role)
        for c in active:
            tone = "certain" if c.certainty == "certain" else "suspected"
            for q, kind in [(q, "complication") for q in c.complication_quotes] + [(q, "intervention") for q in c.intervention_quotes]:
                out.setdefault(q.document_id, []).append(
                    s.Highlight(start=q.start, end=q.end, kind=kind, tone=tone, citation_id=q.citation_id, complication_id=c.id)
                )
        res = self.result(eid)
        case = self.clinical.case(eid)
        if res and case:
            cit = {c.id: c for c in res.citations}
            intra = [res.intraoperative.no_complications_stated] if res.intraoperative.no_complications_stated else []
            intra += [e for e in res.intraoperative.events]
            for item in intra:
                q = self.quote(case, cit.get(item.citation_id))
                if q:
                    out.setdefault(q.document_id, []).append(
                        s.Highlight(start=q.start, end=q.end, kind="intraoperative", tone="info", citation_id=q.citation_id)
                    )
        for v in out.values():
            v.sort(key=lambda h: (h.start, h.end))
        return out

    def document_view(self, eid: str, doc, highlights: dict[str, list[s.Highlight]]) -> s.DocumentView:
        did = doc.id.split("/", 1)[1]
        return s.DocumentView(
            id=did, encounter_id=eid, document_type=doc.doc_type, document_type_label=doc_type_label(doc.doc_type),
            relative_time=doc.rel_time.display() if doc.rel_time else None, day=doc.day, text=doc.content,
            note=None if doc.has_text else doc.note, metadata=dict(doc.metadata),
            highlights=highlights.get(did, []),
        )

    def day_detail(self, eid: str, day: int, role: str) -> s.DayDetail | None:
        case = self.clinical.case(eid)
        if case is None:
            return None
        hl = self.highlights(eid, role)
        docs = sorted((d for d in case.documents if d.day == day), key=lambda d: (d.rel_time.sort_key if d.rel_time else (0, 0), d.order))
        active, _ = self.complications(eid, role)
        return s.DayDetail(
            encounter_id=eid, day=day, documents=[self.document_view(eid, d, hl) for d in docs],
            complications=[c for c in active if c.day == day],
        )

    def document(self, eid: str, document_id: str, role: str) -> s.DocumentView | None:
        case = self.clinical.case(eid)
        if case is None:
            return None
        doc = next((d for d in case.documents if d.id.split("/", 1)[1] == document_id), None)
        if doc is None:
            return self.erecept_view(eid, case, document_id)
        return self.document_view(eid, doc, self.highlights(eid, role))

    def operation(self, eid: str, role: str) -> s.OperationView | None:
        case = self.clinical.case(eid)
        if case is None:
            return None
        hl = self.highlights(eid, role)
        res = self.result(eid)
        view = s.OperationView(
            encounter_id=eid, operation_name=case.operation_name, day=case.op_start.day if case.op_start else None,
            protocols=[self.document_view(eid, d, hl) for d in case.documents if d.doc_type == "OPE.Protokol"],
            analysis_state=self.analysis_info(eid).state,
        )
        if res:
            cit = {c.id: c for c in res.citations}
            nc = res.intraoperative.no_complications_stated
            view.no_complications_stated = self.quote(case, cit.get(nc.citation_id)) if nc else None
            view.events = [
                s.IntraoperativeEvent(description=e.description, quote=q)
                for e in res.intraoperative.events
                if (q := self.quote(case, cit.get(e.citation_id)))
            ]
        return view

    # ---- eRecept (structured RCP.Lek records, no document text)
    def erecept_quote(self, case: CaseInput, item_id: str) -> s.Quote | None:
        """``med-rx-<i>`` (i-th MedicationRequest of the case) -> a quote of its LekNazev line in the record."""
        if not item_id.startswith("med-rx-"):
            return None
        try:
            order = case.medications[int(item_id.removeprefix("med-rx-")) - 1]
        except (ValueError, IndexError):
            return None
        span = order.name_span()
        text = order.record_text()
        if span is None or not text:
            return None
        return s.Quote(
            citation_id=f"rx-{order.id.split('/', 1)[1]}", text=text[span[0]:span[1]],
            document_id=order.id.split("/", 1)[1], document_type="RCP.Lek",
            day=order.rel_time.day if order.rel_time else None,
            relative_time=order.rel_time.display() if order.rel_time else None, start=span[0], end=span[1],
        )

    def erecept_view(self, eid: str, case: CaseInput, document_id: str) -> s.DocumentView | None:
        order = next((m for m in case.medications if m.id.split("/", 1)[1] == document_id), None)
        if order is None:
            return None
        return s.DocumentView(
            id=document_id, encounter_id=eid, document_type="RCP.Lek", document_type_label=doc_type_label("RCP.Lek"),
            relative_time=order.rel_time.display() if order.rel_time else None,
            day=order.rel_time.day if order.rel_time else None, text=order.record_text(),
            note=None, highlights=[],
        )

    def medication(self, eid: str) -> s.MedicationResponse | None:
        from cdc_harness.medication.extract import medication_from_orders

        case = self.clinical.case(eid)
        if case is None:
            return None
        res = self.result(eid)
        state = self.analysis_info(eid).state
        if res is None or res.medication is None:
            items = [
                s.MedicationEntry(**m.model_dump(exclude={"citation_id"}), quote=self.erecept_quote(case, m.id))
                for m in medication_from_orders(case)
            ]
            return s.MedicationResponse(encounter_id=eid, analysis_state=state, items=items, allergies=[], adverse_effects=[],
                                        op_date=self.clinical.op_date(eid))
        cit = {c.id: c for c in res.citations}
        return s.MedicationResponse(
            encounter_id=eid,
            op_date=self.clinical.op_date(eid),
            analysis_state=state,
            items=[
                s.MedicationEntry(
                    **m.model_dump(exclude={"citation_id"}),
                    quote=self.erecept_quote(case, m.id) if m.source == "eRecept" else self.quote(case, cit.get(m.citation_id)),
                )
                for m in res.medication.items
            ],
            allergies=[
                s.AllergyEntry(substance=a.substance, reaction=a.reaction, quote=self.quote(case, cit.get(a.citation_id)))
                for a in res.medication.allergies
            ],
            adverse_effects=[
                s.AdverseEffectEntry(drug=a.drug, effect=a.effect, quote=self.quote(case, cit.get(a.citation_id)))
                for a in res.medication.adverse_effects
            ],
        )
