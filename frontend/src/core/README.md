# `src/core` – platform-independent core

Everything here is plain TypeScript: **no DOM, no `window`, no React, no Tailwind**.
It is meant to be shared with the planned mobile app (React Native / Expo) unchanged:

- `api/` – types generated from the backend OpenAPI (`npm run gen:api`) and a `fetch`-based client,
- `auth/` – token storage interface (web: `localStorage`, mobile: e.g. SecureStore),
- `domain/` – UI logic without rendering: CDC grade texts, timeline collapsing, medication
  grouping, splitting text into highlighted segments, Czech labels.

React Query hooks (`src/hooks`) are also usable in React Native. Only `src/components`,
`src/pages` and `src/platform/web` are web-specific. A test (`tests/core-purity.test.ts`)
checks that nothing in `core/` imports web-only modules.
