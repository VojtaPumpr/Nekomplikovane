import { useEffect, useRef } from "react";
import type { DocumentView } from "@/core/api/types";
import { splitByHighlights } from "@/core/domain/highlight";

/** Full original text with highlighted citations (complication = background, intervention = underline). */
export function DocumentText({ doc, focusCitationId }: { doc: DocumentView; focusCitationId?: string | null }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!focusCitationId || !ref.current) return;
    const el = ref.current.querySelector(`[data-citation-ids~="${focusCitationId}"]`);
    if (el && "scrollIntoView" in el) (el as HTMLElement).scrollIntoView({ block: "center", behavior: "smooth" });
  }, [focusCitationId]);
  if (!doc.text.trim()) {
    return <p className="text-sm italic text-ink-muted">Dokument bez textu{doc.note ? ` (${doc.note})` : ""}.</p>;
  }
  const pieces = splitByHighlights(doc.text, doc.highlights);
  return (
    <div ref={ref} className="doc-text" data-testid="document-text">
      {pieces.map((p) => {
        if (!p.highlights.length) return <span key={p.start}>{p.text}</span>;
        const main = p.highlights.find((h) => h.kind === "complication") ?? p.highlights[0];
        const ids = p.highlights.map((h) => h.citation_id).join(" ");
        const focused = focusCitationId != null && p.highlights.some((h) => h.citation_id === focusCitationId);
        return (
          <mark key={p.start} data-citation-ids={ids} data-kind={main.kind} data-tone={main.tone}
            className={`hl-${main.kind}-${main.tone}${focused ? " hl-focus" : ""}`}>
            {p.text}
          </mark>
        );
      })}
    </div>
  );
}
