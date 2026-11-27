import type { Highlight } from "../api/types";

export interface TextPiece {
  start: number;
  end: number;
  text: string;
  highlights: Highlight[];
}

/**
 * Split the ORIGINAL document text into pieces so overlapping highlights can be rendered.
 * Offsets come from the backend (content[start:end] == quote); the text is never altered.
 */
export function splitByHighlights(text: string, highlights: Highlight[]): TextPiece[] {
  const valid = highlights.filter((h) => h.start >= 0 && h.end <= text.length && h.end > h.start);
  const cuts = new Set<number>([0, text.length]);
  for (const h of valid) {
    cuts.add(h.start);
    cuts.add(h.end);
  }
  const points = [...cuts].sort((a, b) => a - b);
  const out: TextPiece[] = [];
  for (let i = 0; i < points.length - 1; i++) {
    const start = points[i];
    const end = points[i + 1];
    if (end <= start) continue;
    out.push({ start, end, text: text.slice(start, end), highlights: valid.filter((h) => h.start <= start && h.end >= end) });
  }
  return out;
}
