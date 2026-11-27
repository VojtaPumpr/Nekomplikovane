import { useState } from "react";
import type { ImportRecord } from "@/core/api/types";
import { Button, Modal } from "./ui";

export function ImportDialog({ onClose, onSubmit, busy, result, error }: {
  onClose: () => void; onSubmit: (files: File[]) => void; busy: boolean; result?: ImportRecord[]; error?: string | null;
}) {
  const [files, setFiles] = useState<File[]>([]);
  return (
    <Modal title="Import XML dokumentace" onClose={onClose}
      footer={<><Button onClick={onClose}>Zavřít</Button><Button variant="primary" disabled={!files.length || busy} onClick={() => onSubmit(files)}>Nahrát a analyzovat</Button></>}>
      <input type="file" accept=".xml,application/xml,text/xml" multiple onChange={(e) => setFiles(Array.from(e.target.files ?? []))} />
      <p className="mt-2 text-xs text-ink-muted">Originál se uloží beze změny, převede do FHIR a spustí se analýza na pozadí.</p>
      {error && <p role="alert" className="mt-2 text-sm text-complication-certain">{error}</p>}
      {result && <ul className="mt-3 text-sm">{result.map((r) => <li key={r.id}>{r.filename}: {r.status === "failed" ? `chyba – ${r.error}` : "přijato ke zpracování"}</li>)}</ul>}
    </Modal>
  );
}
