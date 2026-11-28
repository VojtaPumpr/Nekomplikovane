import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import type { Quote } from "@/core/api/types";
import { DocumentText } from "@/components/DocumentText";
import { MedicationView } from "@/components/MedicationView";
import { Card, ErrorState, Modal, Skeleton } from "@/components/ui";
import { useApi } from "@/hooks/api";
import { DayFormatProvider, useDayFormat } from "@/hooks/dates";
import { useMedication, usePatient } from "@/hooks/queries";
import { useQuery } from "@tanstack/react-query";

function QuoteDocument({ encounterId, quote, onClose }: { encounterId: string; quote: Quote; onClose: () => void }) {
  const api = useApi();
  const doc = useQuery({ queryKey: ["document", encounterId, quote.document_id], queryFn: () => api.document(encounterId, quote.document_id) });
  const fmt = useDayFormat();
  return (
    <Modal title={`${quote.document_type === "RCP.Lek" ? "eRecept (RCP.Lek)" : quote.document_type} ${fmt.rel(quote.relative_time)}`.trim()} onClose={onClose}>
      {doc.data ? (
        <DocumentText doc={{ ...doc.data, highlights: [{ start: quote.start, end: quote.end, kind: "intraoperative", tone: "info", citation_id: quote.citation_id, complication_id: null }] }}
          focusCitationId={quote.citation_id} />
      ) : <Skeleton />}
    </Modal>
  );
}

export function MedicationPage() {
  const { patientId = "", encounterId = "" } = useParams();
  const patient = usePatient(patientId);
  const med = useMedication(encounterId);
  const [monitoredOnly, setMonitoredOnly] = useState(true);
  const [quote, setQuote] = useState<Quote | null>(null);
  return (
    <DayFormatProvider opDate={med.data?.op_date}>
    <div className="mx-auto max-w-4xl space-y-3">
      <Link to={`/patients/${patientId}`} className="text-sm font-semibold text-primary underline">← Zpět na pacienta</Link>
      <h1 className="text-2xl font-extrabold text-primary">Farmakoterapie{patient.data ? ` – ${patient.data.name}` : ""}</h1>
      {med.isLoading ? <Card><Skeleton lines={6} /></Card> : med.isError || !med.data ? <Card><ErrorState onRetry={() => med.refetch()} /></Card> : (
        <MedicationView data={med.data} monitoredOnly={monitoredOnly} onToggleMonitored={setMonitoredOnly} onQuote={setQuote} />
      )}
      {quote && <QuoteDocument encounterId={encounterId} quote={quote} onClose={() => setQuote(null)} />}
    </div>
    </DayFormatProvider>
  );
}
