import type { Config } from "tailwindcss";
import { colors } from "./src/theme/tokens";

// Colors come ONLY from src/theme/tokens.ts (UI is preliminary and will be redesigned).
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: { extend: { colors, fontFamily: { sans: ["Inter", "system-ui", "Segoe UI", "Roboto", "sans-serif"] } } },
  plugins: [],
} satisfies Config;
