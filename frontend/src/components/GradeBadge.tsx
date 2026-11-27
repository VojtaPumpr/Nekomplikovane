import type { OverallGrade } from "@/core/api/types";
import { overallGradeLabel } from "@/core/domain/grades";
import { IconCheck, IconWarning } from "./Icons";

const TONE_CLASS: Record<OverallGrade["tone"], string> = {
  certain: "bg-complication-certain-bg text-complication-certain border-complication-certain-border",
  suspected: "bg-complication-suspected-bg text-complication-suspected border-complication-suspected-border",
  none: "bg-no-complication-bg text-no-complication border-no-complication-border",
  unavailable: "bg-unavailable-bg text-unavailable border-unavailable-border",
  running: "bg-unavailable-bg text-unavailable border-unavailable-border",
  pending_review: "bg-unavailable-bg text-unavailable border-unavailable-border",
};

export function GradeBadge({ grade }: { grade: OverallGrade }) {
  return (
    <span data-testid="overall-grade" data-tone={grade.tone}
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-bold ${TONE_CLASS[grade.tone]}`}>
      {grade.tone === "none" ? <IconCheck /> : grade.tone === "certain" || grade.tone === "suspected" ? <IconWarning /> : null}
      {overallGradeLabel(grade)}
    </span>
  );
}
