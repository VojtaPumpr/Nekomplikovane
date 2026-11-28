import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { AdmissionReason, PatientHeader } from "@/components/PatientHeader";
import { ConsentsModal, MedicationTeaser, PreviousEncounters } from "@/components/Panels";
import { IconChevron, IconClipboard } from "@/components/Icons";
import { Button, Card, ErrorState, Skeleton } from "@/components/ui";
import { useConsents, useEncounters, usePatient } from "@/hooks/queries";
import { useAuth } from "@/hooks/api";
import { DailyRecordSection } from "./DailyRecordSection";
import { EncounterSection } from "./EncounterSection";

export function PatientPage() {
  const { patientId = "" } = useParams();
  const navigate = useNavigate();
  const patient = usePatient(patientId);
  const encounters = useEncounters(patientId);
  const [consentsOpen, setConsentsOpen] = useState(false);
  const [visitMode, setVisitMode] = useState(false);
  const consents = useConsents(patientId, consentsOpen);
  const { user } = useAuth();

  // Switching to another patient must not keep the visit mode (and its editor) open.
  useEffect(() => {
    setVisitMode(false);
  }, [patientId]);

  if (patient.isLoading) return <Card><Skeleton lines={5} /></Card>;
  if (patient.isError || !patient.data) return <Card><ErrorState message={(patient.error as Error)?.message} onRetry={() => patient.refetch()} /></Card>;
  const p = patient.data;
  const current = p.current_encounter_id;
  const previous = (encounters.data ?? []).filter((e) => !e.is_current);
  const canUseVisitMode = !!current && !!user && user.role !== "patient";

  return (
    <div className="mx-auto max-w-6xl space-y-3">
      <PatientHeader patient={p} onOpenConsents={() => setConsentsOpen(true)} />
      <AdmissionReason reason={p.admission_reason} />
      {current ? (
        <EncounterSection
          key={current}
          encounterId={current}
          title="Současná hospitalizace"
          between={
            <>
              <MedicationTeaser onOpen={() => navigate(`/patients/${p.id}/encounters/${current}/medication`)} />
              {canUseVisitMode && (
                <>
                  <Button
                    variant="primary"
                    className="w-full justify-between py-3 text-base"
                    aria-expanded={visitMode}
                    aria-controls={visitMode ? `visit-mode-${current}` : undefined}
                    onClick={() => setVisitMode((open) => !open)}
                  >
                    <span className="flex items-center gap-2">
                      <IconClipboard /> Režim vizity
                    </span>
                    <IconChevron open={visitMode} />
                  </Button>
                  {visitMode && (
                    <div id={`visit-mode-${current}`}>
                      <DailyRecordSection key={`daily-${current}`} encounterId={current} />
                    </div>
                  )}
                </>
              )}
            </>
          }
        />
      ) : (
        <Card className="p-4 text-sm text-ink-muted">Pacient nemá v systému žádnou hospitalizaci.</Card>
      )}
      <PreviousEncounters encounters={previous} renderEncounter={(e) => <EncounterSection encounterId={e.id} title={`Hospitalizace ${e.case_id}`} />} />
      {consentsOpen && <ConsentsModal consents={consents.data} loading={consents.isLoading} onClose={() => setConsentsOpen(false)} />}
    </div>
  );
}
