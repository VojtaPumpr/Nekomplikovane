import type { AnalysisInfo } from "@/core/api/types";
import { gradeCandidatesText, isAbstention, visibleWarnings } from "@/core/domain/analysis";
import { IconWarning } from "./Icons";

/** Abstention (grade not assigned) and warnings of the AI analysis (spec: uncertainty / triage). */
export function AnalysisNotes({ analysis }: { analysis: AnalysisInfo }) {
  const warnings = visibleWarnings(analysis);
  const abstained = isAbstention(analysis);
  if (!abstained && warnings.length === 0) return null;
  return (
    <div className="mb-3 space-y-2" data-testid="analysis-notes">
      {abstained && (
        <div role="status" data-testid="abstention"
          className="flex items-start gap-2 rounded-lg border border-complication-suspected-border bg-complication-suspected-bg p-3 text-sm">
          <span className="mt-0.5 text-complication-suspected"><IconWarning /></span>
          <span>
            <strong>Stupeň nepřidělen – nutné posouzení lékařem.</strong>{" "}
            Opakované běhy modelu se neshodly
            {analysis.grade_candidates.length > 0 ? `; možné stupně: ${gradeCandidatesText(analysis.grade_candidates)}.` : "."}
          </span>
        </div>
      )}
      {warnings.length > 0 && (
        <ul className="space-y-1 text-sm" data-testid="analysis-warnings" aria-label="Upozornění analýzy">
          {warnings.map((w) => (
            <li key={`${w.code}:${w.message}`} data-severity={w.severity}
              className={w.severity === "critical" ? "text-complication-certain" : "text-ink-muted"}>
              • {w.message}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
