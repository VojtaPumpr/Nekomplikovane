/**
 * Design tokens. Colors are defined here and nowhere else.
 * Plain values (no DOM, no Tailwind dependency) so a future mobile app can reuse them.
 * Contrast of text on the *-bg colors meets WCAG AA.
 */
export const colors = {
  primary: { DEFAULT: "#13235b", light: "#1f3a8a", contrast: "#ffffff" },
  surface: { DEFAULT: "#ffffff", muted: "#f3f5fa", border: "#d9dee9" },
  ink: { DEFAULT: "#1b2235", muted: "#55607a" },
  "complication-certain": { DEFAULT: "#b42318", bg: "#fde4e1", border: "#f5b5ac" },
  "complication-suspected": { DEFAULT: "#8a5a00", bg: "#fff3cd", border: "#f2d27a" },
  "no-complication": { DEFAULT: "#16703a", bg: "#e3f4e8", border: "#a7d8b6" },
  unavailable: { DEFAULT: "#55607a", bg: "#eceff4", border: "#cfd5e1" },
  adverse: { DEFAULT: "#9a3d00", bg: "#ffe8d6", border: "#f8c39b" },
  info: { DEFAULT: "#1f4f99", bg: "#e4edfb" },
  // management statistics table (header in the orange of the KZP portal, darkened for AA contrast)
  stats: { header: "#b45309", "header-ink": "#ffffff", reference: "#b42318", "reference-bg": "#f3f5fa", group: "#fff4e0", total: "#fef9c3" },
} as const;

export type ToneName = "certain" | "suspected" | "none" | "unavailable" | "running" | "pending_review";
