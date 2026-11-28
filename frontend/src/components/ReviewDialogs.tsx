import { useState } from "react";
import type { Complication, Grade, ReasonCode } from "@/core/api/types";
import { formatDateTime } from "@/core/domain/format";
import { GRADES } from "@/core/domain/grades";
import { HISTORY_ACTION_LABELS, REASON_LABELS } from "@/core/domain/labels";
import { useDayFormat } from "@/hooks/dates";
import { Button, Modal } from "./ui";

const REASONS = Object.keys(REASON_LABELS) as ReasonCode[];

function ReasonFields({ reason, setReason, text, setText }: { reason: ReasonCode; setReason: (r: ReasonCode) => void; text: string; setText: (t: string) => void }) {
  return (
    <div className="space-y-3">
      <label className="block text-sm font-semibold">
        Důvod
        <select className="mt-1 w-full rounded-lg border border-surface-border p-2" value={reason} onChange={(e) => setReason(e.target.value as ReasonCode)}>
          {REASONS.map((r) => <option key={r} value={r}>{REASON_LABELS[r]}</option>)}
        </select>
      </label>
      <label className="block text-sm font-semibold">
        Poznámka (volitelně)
        <textarea className="mt-1 w-full rounded-lg border border-surface-border p-2" rows={3} value={text} onChange={(e) => setText(e.target.value)} />
      </label>
    </div>
  );
}

export function RejectDialog({ c, onCancel, onSubmit }: { c: Complication; onCancel: () => void; onSubmit: (reason: ReasonCode, text?: string) => void }) {
  const fmt = useDayFormat();
  const [reason, setReason] = useState<ReasonCode>("not_a_complication");
  const [text, setText] = useState("");
  return (
    <Modal title="Zamítnout návrh komplikace" onClose={onCancel}
      footer={<><Button onClick={onCancel}>Zrušit</Button><Button variant="danger" onClick={() => onSubmit(reason, text || undefined)}>Zamítnout</Button></>}>
      <p className="mb-3 text-sm">{fmt.day(c.day)} – „{c.complication_quotes[0]?.text ?? c.description}“</p>
      <ReasonFields reason={reason} setReason={setReason} text={text} setText={setText} />
    </Modal>
  );
}

export function RegradeDialog({ c, onCancel, onSubmit }: { c: Complication; onCancel: () => void; onSubmit: (grade: Grade, reason: ReasonCode, text?: string) => void }) {
  const [grade, setGrade] = useState<Grade>((c.grade as Grade) ?? (c.grade_candidates[0] as Grade) ?? "I");
  const [reason, setReason] = useState<ReasonCode>("wrong_severity");
  const [text, setText] = useState("");
  return (
    <Modal title="Změnit stupeň Clavien–Dindo" onClose={onCancel}
      footer={<><Button onClick={onCancel}>Zrušit</Button><Button variant="primary" onClick={() => onSubmit(grade, reason, text || undefined)}>Uložit</Button></>}>
      <label className="mb-3 block text-sm font-semibold">
        Nový stupeň
        <select className="mt-1 w-full rounded-lg border border-surface-border p-2" value={grade} onChange={(e) => setGrade(e.target.value as Grade)}>
          {GRADES.map((g) => <option key={g} value={g}>{g}</option>)}
        </select>
      </label>
      <ReasonFields reason={reason} setReason={setReason} text={text} setText={setText} />
    </Modal>
  );
}

export function ConfirmGradeDialog({ c, onCancel, onSubmit }: { c: Complication; onCancel: () => void; onSubmit: (grade: Grade) => void }) {
  const [grade, setGrade] = useState<Grade>(c.grade_candidates[c.grade_candidates.length - 1] as Grade);
  return (
    <Modal title="Potvrdit komplikaci" onClose={onCancel}
      footer={<><Button onClick={onCancel}>Zrušit</Button><Button variant="primary" onClick={() => onSubmit(grade)}>Potvrdit</Button></>}>
      <p className="mb-3 text-sm">AI navrhla více stupňů ({c.grade_candidates.join("/")}), typicky kvůli neuvedenému typu anestezie. Vyberte stupeň:</p>
      <div className="flex gap-2">
        {c.grade_candidates.map((g) => (
          <Button key={g} variant={g === grade ? "primary" : "secondary"} onClick={() => setGrade(g as Grade)}>{g}</Button>
        ))}
      </div>
    </Modal>
  );
}

export function HistoryDialog({ c, onClose }: { c: Complication; onClose: () => void }) {
  return (
    <Modal title="Historie komplikace" onClose={onClose}>
      <ol className="space-y-3 text-sm">
        {c.history.map((h, i) => (
          <li key={i} className="rounded-lg bg-surface-muted p-3">
            <div className="flex flex-wrap justify-between gap-2 font-semibold">
              <span>{HISTORY_ACTION_LABELS[h.action] ?? h.action}{h.grade ? ` – ${h.grade}` : ""}</span>
              <span className="text-ink-muted">{formatDateTime(h.at)}</span>
            </div>
            <div className="text-ink-muted">{h.actor}</div>
            {h.reason_code && <div>Důvod: {REASON_LABELS[h.reason_code as ReasonCode] ?? h.reason_code}{h.reason_text ? ` – ${h.reason_text}` : ""}</div>}
            {h.detail && <div className="text-ink-muted">{h.detail}</div>}
          </li>
        ))}
      </ol>
    </Modal>
  );
}
