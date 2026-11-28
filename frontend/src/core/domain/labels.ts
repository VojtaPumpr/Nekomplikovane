import type { MedicationCategory, MedicationPhase, ReasonCode, Role } from "../api/types";

export const REASON_LABELS: Record<ReasonCode, string> = {
  not_a_complication: "Nejde o komplikaci",
  planned_care: "Plánovaná péče",
  wrong_day: "Špatný den",
  wrong_severity: "Špatná závažnost",
  missed_information: "AI přehlédla informaci",
  other: "Jiný důvod",
};

export const PHASE_LABELS: Record<MedicationPhase, string> = {
  preoperative: "Předoperační",
  perioperative: "Perioperační (D0)",
  postoperative: "Pooperační",
  discharge: "Propouštěcí medikace",
};

export const CATEGORY_LABELS: Record<MedicationCategory, string> = {
  chemotherapy: "Chemoterapie",
  antibiotic: "Antibiotika",
  antiplatelet: "Antiagregancia",
  anticoagulant: "Antikoagulancia",
  thrombolytic: "Trombolytika",
  analgesic: "Analgetika",
  other: "Ostatní",
};

export const ROLE_LABELS: Record<Role, string> = {
  doctor: "Lékař",
  staff: "Personál",
  patient: "Pacient",
  admin: "Administrátor",
  management: "Vedení",
};

export const GENDER_LABELS: Record<string, string> = { male: "Muž", female: "Žena", other: "Jiné", unknown: "Neuvedeno" };

export const HISTORY_ACTION_LABELS: Record<string, string> = {
  ai_proposal: "Návrh AI",
  confirm: "Potvrzeno",
  reject: "Zamítnuto",
  regrade: "Změna stupně",
  undo: "Vráceno",
  remove_citation: "Citace odebrána jako nerelevantní",
  restore_citation: "Citace obnovena",
};
