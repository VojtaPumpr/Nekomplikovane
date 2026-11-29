import { dayLabel } from "@/core/domain/days";
import { complicationTone, gradeCellText, maxGrade, overallGradeLabel } from "@/core/domain/grades";
import { splitByHighlights } from "@/core/domain/highlight";
import { groupMedication } from "@/core/domain/medication";
import { buildTimelineRows, dayTitle } from "@/core/domain/timeline";
import { formatDate } from "@/core/domain/format";
import { comp, day } from "./fixtures";

describe("grades", () => {
  it("formats the CDC cell", () => {
    expect(gradeCellText(comp())).toBe("I");
    expect(gradeCellText(comp({ status: "ai_suspected", certainty: "suspected", grade: null, grade_candidates: ["II"] }))).toBe("susp. II");
    expect(gradeCellText(comp({ status: "ai_suspected", certainty: "suspected", grade: null, grade_candidates: ["IIIa", "IIIb"] }))).toBe("susp. IIIa/IIIb");
    expect(gradeCellText(comp({ status: "regraded", grade: "IIIb", grade_candidates: ["IIIb"] }))).toBe("IIIb");
  });
  it("tones and labels", () => {
    expect(complicationTone(comp({ status: "confirmed" }))).toBe("certain");
    expect(complicationTone(comp({ status: "ai_suspected", certainty: "suspected" }))).toBe("suspected");
    expect(overallGradeLabel({ tone: "suspected", grade: "IIIa", suspected_grade: "IIIb" })).toBe("Clavien–Dindo: IIIa, suspektně IIIb");
    expect(overallGradeLabel({ tone: "none", grade: null, suspected_grade: null })).toBe("Bez komplikací");
    expect(overallGradeLabel({ tone: "unavailable", grade: null, suspected_grade: null })).toBe("Analýza nedostupná");
    expect(maxGrade(["II", "IVa", "IIIb"])).toBe("IVa");
  });
  it("labels days and dates", () => {
    expect([dayLabel(-3), dayLabel(0), dayLabel(5)]).toEqual(["D-3", "D0", "D+5"]);
    expect(formatDate("1985-06-11")).toBe("11. 6. 1985");
  });
});

describe("timeline", () => {
  const hospital = Array.from({ length: 15 }, (_, i) => day(i - 2));
  hospital[0] = day(-2, { is_admission: true });
  hospital[2] = day(0, { is_operation: true });
  hospital[7] = day(5, { complication_tone: "suspected", complication_quote: "nauzea" });
  hospital[14] = day(12, { is_discharge: true });

  it("keeps events and neighbours, collapses the rest, newest on top", () => {
    const rows = buildTimelineRows([...hospital, day(21, { section: "after_discharge" }), day(-24, { section: "before_admission" })], new Set());
    const labels = rows.map((r) => (r.kind === "day" ? `d${r.day.day}` : r.kind === "gap" ? `gap${r.from}..${r.to}` : r.label));
    expect(labels).toEqual(["Po propuštění", "d12", "gap7..11", "d6", "d5", "d4", "gap1..3", "d0", "gap-1..-1", "d-2", "Před přijetím"]);
    const gap = rows.find((r) => r.kind === "gap" && r.from === 7);
    expect(gap && gap.kind === "gap" && gap.label).toBe("… 5 dní (D+7 až D+11)");
  });

  it("shows the later days of a complication and the nearest recorded neighbours", () => {
    // days 3, 4 and 6 have no documents; complication starts D+5, drainage cited on D+8
    const days = [
      day(-2, { is_admission: true }), day(-1), day(0, { is_operation: true }), day(1), day(2),
      day(5, { complication_tone: "certain", complication_quote: "absces" }), day(7),
      day(8, { complication_tone: "certain", complication_course: true, complication_quote: "CT drenáž" }),
      day(9), day(10), day(11), day(12), day(13, { is_discharge: true }),
    ];
    const rows = buildTimelineRows(days, new Set());
    const visible = rows.filter((r) => r.kind === "day").map((r) => (r.kind === "day" ? r.day.day : null));
    expect(visible).toEqual([13, 9, 8, 7, 5, 2, 0, -2]); // 2 = nearest day before D+5, 7 and 9 around D+8
    const course = days.find((d) => d.day === 8)!;
    expect(dayTitle(course)).toEqual({ title: "Průběh komplikace", text: "CT drenáž" });
  });

  it("expands a gap in place", () => {
    const rows = buildTimelineRows(hospital, new Set(["gap:7:11"]));
    const labels = rows.map((r) => (r.kind === "day" ? `d${r.day.day}` : r.key));
    expect(labels.slice(0, 7)).toEqual(["d12", "gap:7:11", "d11", "d10", "d9", "d8", "d7"]);
  });

  it("does not collapse short stays", () => {
    const rows = buildTimelineRows(hospital.slice(0, 8), new Set());
    expect(rows.every((r) => r.kind === "day")).toBe(true);
  });
});

describe("highlights", () => {
  it("splits text without altering it, overlapping marks", () => {
    const text = "Od noci nauzea, 2x zvracela, opětovně zavedena NGS.";
    const pieces = splitByHighlights(text, [
      { start: 0, end: 27, kind: "complication", tone: "certain", citation_id: "a", complication_id: null },
      { start: 16, end: 50, kind: "intervention", tone: "certain", citation_id: "b", complication_id: null },
    ]);
    expect(pieces.map((p) => p.text).join("")).toBe(text);
    expect(pieces.find((p) => p.start === 16)?.highlights.map((h) => h.citation_id)).toEqual(["a", "b"]);
  });
});

describe("medication grouping", () => {
  it("orders phases and lists all medication without categories", () => {
    const phases = groupMedication([
      { id: "1", name: "cefazolin", dose: "", phase: "perioperative", category: "antibiotic", atc: "J01DB04", atc_is_guess: true, source: "text", day: 0, quote: null },
      { id: "2", name: "Controloc", dose: "", phase: "preoperative", category: "other", atc: null, atc_is_guess: false, source: "text", day: -3, quote: null },
    ]);
    expect(phases.map((p) => p.phase)).toEqual(["preoperative", "perioperative", "postoperative", "discharge"]);
    expect(phases[0].items.map((m) => m.name)).toEqual(["Controloc"]);
    expect(phases[1].items.map((m) => m.name)).toEqual(["cefazolin"]);
    expect(phases[2].items).toEqual([]); // phase without medication
    expect(groupMedication([])[0].items).toEqual([]);
  });
});

import { gradeCandidatesText, isAbstention, visibleWarnings } from "@/core/domain/analysis";

describe("analysis notes", () => {
  it("detects abstention and formats candidates", () => {
    expect(isAbstention({ state: "done", grade: "not_assigned" })).toBe(true);
    expect(isAbstention({ state: "done", grade: "II" })).toBe(false);
    expect(gradeCandidatesText(["none", "I", "II"])).toBe("bez komplikací / I / II");
  });

  it("keeps only warnings for the doctor, critical first, without duplicates", () => {
    const w = visibleWarnings({
      warning_details: [
        { code: "INCOMPLETE_DOCUMENTATION", severity: "info", message: "a" },
        { code: "ICU_WITHOUT_ORGAN_DYSFUNCTION", severity: "warning", message: "b" },
        { code: "RUN_DISAGREEMENT", severity: "warning", message: "c" },
        { code: "CITATION_NOT_FOUND", severity: "critical", message: "d" },
        { code: "ICU_WITHOUT_ORGAN_DYSFUNCTION", severity: "warning", message: "b" },
      ],
    });
    expect(w.map((x) => x.message)).toEqual(["d", "b"]);
  });
});

describe("real dates instead of D±N", () => {
  it("formats days and relative times from the operation date", async () => {
    const { dayDate, dayText, relativeText } = await import("@/core/domain/days");
    expect(dayDate(0, "2025-03-12")).toBe("12. 3. 2025");
    expect(dayDate(20, "2025-03-12")).toBe("1. 4. 2025");
    expect(dayDate(-3, "2025-01-02")).toBe("30. 12. 2024");
    expect(dayText(5, null)).toBe("D+5"); // fallback without op date
    expect(relativeText("D+5 05:43", "2025-03-12")).toBe("17. 3. 2025 05:43");
    expect(relativeText("D-2 8:05:00", "2025-03-12")).toBe("10. 3. 2025 08:05");
    expect(relativeText("D+5 05:43", undefined)).toBe("D+5 05:43");
    expect(relativeText("neznámé", "2025-03-12")).toBe("neznámé");
  });
  it("timeline gap label uses dates", () => {
    const days = Array.from({ length: 14 }, (_, i) => day(i - 1, i === 1 ? { is_operation: true } : {}));
    const rows = buildTimelineRows(days, new Set(), "2025-03-12");
    const gap = rows.find((r) => r.kind === "gap");
    expect(gap && gap.kind === "gap" && gap.label).toMatch(/\(\d+\. 3\. 2025 až \d+\. 3\. 2025\)/);
  });
});
