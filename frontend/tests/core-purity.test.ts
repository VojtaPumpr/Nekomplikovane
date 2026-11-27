import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

// src/core must stay platform independent (shared with the future mobile app).
function files(dir: string): string[] {
  return readdirSync(dir).flatMap((f) => {
    const p = join(dir, f);
    return statSync(p).isDirectory() ? files(p) : p.endsWith(".ts") ? [p] : [];
  });
}

it("core has no DOM / React / web-only imports", () => {
  const banned = [/from "react/, /from "react-dom/, /\bwindow\./, /\bdocument\./, /localStorage/, /tailwind/i];
  for (const f of files(join(__dirname, "..", "src", "core"))) {
    const src = readFileSync(f, "utf8");
    for (const re of banned) expect({ f, hit: re.test(src) }).toEqual({ f, hit: false });
  }
});
