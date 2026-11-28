import type { MedicationCategory, MedicationEntry, MedicationPhase } from "../api/types";
import { PHASE_LABELS } from "./labels";

export const PHASES: MedicationPhase[] = ["preoperative", "perioperative", "postoperative", "discharge"];
export const CATEGORIES: MedicationCategory[] = [
  "chemotherapy", "antibiotic", "antiplatelet", "anticoagulant", "thrombolytic", "analgesic", "other",
];

export interface MedicationPhaseView {
  phase: MedicationPhase;
  label: string;
  items: MedicationEntry[];
}

/** Phases in the order of spec 9.4 with all their medication (no category grouping).
 *  Categories without any record are not listed; a phase without medication stays empty. */
export function groupMedication(items: MedicationEntry[]): MedicationPhaseView[] {
  return PHASES.map((phase) => {
    const inPhase = CATEGORIES.flatMap((category) =>
      items.filter((i) => i.phase === phase && i.category === category),
    );
    return { phase, label: PHASE_LABELS[phase], items: inPhase };
  });
}
