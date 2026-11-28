import type { MedicationCategory, MedicationEntry, MedicationPhase } from "../api/types";
import { CATEGORY_LABELS, PHASE_LABELS } from "./labels";

export const PHASES: MedicationPhase[] = ["preoperative", "perioperative", "postoperative", "discharge"];
export const CATEGORIES: MedicationCategory[] = [
  "chemotherapy", "antibiotic", "antiplatelet", "anticoagulant", "thrombolytic", "analgesic", "other",
];
export const MONITORED = new Set<MedicationCategory>(CATEGORIES.filter((c) => c !== "other"));

export interface MedicationGroup {
  category: MedicationCategory;
  label: string;
  items: MedicationEntry[];
}

export interface MedicationPhaseView {
  phase: MedicationPhase;
  label: string;
  groups: MedicationGroup[];
}

/** Phases × categories in the order of spec 9.4. Categories without any record are not listed
 * (team feedback: no "nezaznamenáno" rows); a phase without medication stays, with an empty group list. */
export function groupMedication(items: MedicationEntry[], monitoredOnly: boolean): MedicationPhaseView[] {
  return PHASES.map((phase) => {
    const groups: MedicationGroup[] = [];
    for (const category of CATEGORIES) {
      if (monitoredOnly && !MONITORED.has(category)) continue;
      const inGroup = items.filter((i) => i.phase === phase && i.category === category);
      if (!inGroup.length) continue;
      groups.push({ category, label: CATEGORY_LABELS[category], items: inGroup });
    }
    return { phase, label: PHASE_LABELS[phase], groups };
  });
}
