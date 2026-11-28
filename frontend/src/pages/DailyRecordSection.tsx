import { useEffect, useRef, useState } from "react";
import { DailyRecordCard, type DraftStatus } from "@/components/DailyRecordCard";
import { Card, ErrorState, Skeleton } from "@/components/ui";
import { useAuth } from "@/hooks/api";
import { useDailyRecord, useSaveDailyRecord, useSaveDraft, useStartAnalysis } from "@/hooks/queries";
import { useToast } from "./toast";

const AUTOSAVE_MS = 1000;

/** Container of today's record of the current hospitalization (documentation/denni_zaznam.md). */
export function DailyRecordSection({ encounterId }: { encounterId: string }) {
  const { user } = useAuth();
  const toast = useToast();
  const record = useDailyRecord(encounterId);
  const draft = useSaveDraft(encounterId);
  const save = useSaveDailyRecord(encounterId);
  const start = useStartAnalysis(encounterId);
  const [text, setText] = useState<string | null>(null);
  const [status, setStatus] = useState<DraftStatus>("idle");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const canEdit = user?.role === "doctor";
  const date = record.data?.date;

  // first load: the field shows the latest draft (e.g. from the phone) or the saved record
  useEffect(() => {
    if (record.data && text === null) setText(record.data.text);
  }, [record.data, text]);
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);

  if (record.isLoading) return <Card><Skeleton lines={4} label="Načítám dnešní záznam…" /></Card>;
  if (record.isError || !record.data) return <Card><ErrorState message={(record.error as Error)?.message} onRetry={() => record.refetch()} /></Card>;

  const saveDraft = (value: string) => {
    if (!date) return;
    setStatus("saving");
    draft.mutate({ date, text: value }, { onSuccess: () => setStatus("saved"), onError: () => setStatus("error") });
  };
  const change = (value: string) => {
    setText(value);
    setStatus("dirty");
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => saveDraft(value), AUTOSAVE_MS);
  };
  const pasteYesterday = () => {
    const prev = record.data?.previous;
    if (!prev) return;
    const current = text ?? "";
    if (current.trim() && !window.confirm("Nahradit text v poli včerejším záznamem?")) return;
    change(prev.text);
  };
  const saveToDocumentation = () => {
    if (!date || !text?.trim()) return;
    if (timer.current) { clearTimeout(timer.current); timer.current = null; }
    save.mutate({ date, text }, {
      onSuccess: () => { setStatus("idle"); toast({ text: "Dnešní záznam uložen do dokumentace" }); },
      onError: (e) => toast({ text: `Uložení se nezdařilo: ${(e as Error).message}` }),
    });
  };

  return (
    <DailyRecordCard
      record={record.data}
      value={text ?? record.data.text}
      canEdit={canEdit}
      draftStatus={status}
      saving={save.isPending}
      onChange={change}
      onPasteYesterday={pasteYesterday}
      onSave={saveToDocumentation}
      onStartAnalysis={canEdit ? () => start.mutate() : undefined}
      startingAnalysis={start.isPending}
    />
  );
}
