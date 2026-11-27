import type { PatientDetail } from "@/core/api/types";
import { formatDate } from "@/core/domain/format";
import { GENDER_LABELS } from "@/core/domain/labels";
import { GradeBadge } from "./GradeBadge";
import { IconBed, IconCalendar, IconDocument, IconId, IconPhone, IconUser, IconWarning } from "./Icons";
import { Button, Card } from "./ui";

export function PatientHeader({ patient, onOpenConsents }: { patient: PatientDetail; onOpenConsents: () => void }) {
  const items = [
    { icon: <IconCalendar />, text: `* ${formatDate(patient.birth_date)}${patient.age != null ? ` (${patient.age} let)` : ""}` },
    { icon: <IconUser />, text: GENDER_LABELS[patient.gender] ?? patient.gender },
    { icon: <IconId />, text: `RČ: ${patient.rc ?? "—"}` },
    { icon: <IconId />, text: `ID pacienta: ${patient.id}` },
    { icon: <IconPhone />, text: `Tel.: ${patient.phone ?? "—"}` },
  ];
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-2">
          <h1 className="text-2xl font-extrabold text-primary md:text-3xl">{patient.name}</h1>
          <div className="flex flex-wrap items-center gap-2">
            <GradeBadge grade={patient.overall_grade} />
            {patient.allergies.length > 0 && (
              <span className="inline-flex items-center gap-1 rounded-full border border-complication-certain-border bg-complication-certain-bg px-2.5 py-0.5 text-xs font-bold text-complication-certain">
                <IconWarning /> Alergie: {patient.allergies.map((a) => a.text).join(", ")}
              </span>
            )}
            {patient.case_ids.length > 0 && <span className="text-xs text-ink-muted">Případ: {patient.case_ids.join(", ")}</span>}
          </div>
        </div>
        <Button onClick={onOpenConsents}><IconDocument /> Udělené souhlasy</Button>
      </div>
      <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink">
        {items.map((it, i) => (
          <li key={i} className="flex items-center gap-1.5 text-ink-muted"><span className="text-primary">{it.icon}</span>{it.text}</li>
        ))}
      </ul>
    </div>
  );
}

export function AdmissionReason({ reason }: { reason: string | null | undefined }) {
  return (
    <Card className="flex items-start gap-3 px-4 py-3">
      <span className="mt-0.5 text-primary"><IconBed width="1.5em" height="1.5em" /></span>
      <p className="text-sm md:text-base">
        <strong className="text-primary">Důvod hospitalizace: </strong>
        {reason ?? "neuvedeno"}
      </p>
    </Card>
  );
}
