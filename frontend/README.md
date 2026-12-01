# Frontend

React + Vite single-page app for Placement AI. Use the root
[README](../README.md) for the complete first-time setup and service startup
sequence; this guide covers frontend-only development.

## Setup

```bash
cd frontend
npm ci
```

Create `.env`:

```env
VITE_API_BASE_URL=http://localhost:8001
```

## Run

```bash
npm run dev
```

App: [http://localhost:5173](http://localhost:5173)

Other scripts:

```bash
npm run build
npm run preview
npm test
npm run lint
```

`npm run lint` is currently declared without ESLint or its config plugins in
`package.json`; it will fail until those development dependencies are added.
`npm run build` is available with the checked-in lockfile. `npm test` runs
Vitest, but the existing `App.test.jsx` cases still expect the pre-auth route
behavior; the focused dashboard tests can be run with
`npm test -- src/features/dashboard/Dashboard.test.jsx`.

## Routes

| Path | Screen | Auth |
|---|---|---|
| `/login`, `/signup` | Auth (split layout) | Public |
| `/` | Dashboard | Required |
| `/practice` | Adaptive practice | Required |
| `/interview` | Mock interview | Required |
| `/jobs` | Job match, skill-gap, tailored resume | Required |

Shared chrome: `src/shared/components/Layout.jsx` (sidebar, theme, logout).
The dashboard at `/` is the authenticated student overview; its API and data
contract are documented in
[`backend/app/features/dashboard/README.md`](../backend/app/features/dashboard/README.md).

## Layout of `src/`

```
src/
├── App.jsx
├── shared/
│   ├── api/httpClient.js      # Axios + token refresh
│   ├── auth/                  # AuthContext, token storage
│   └── components/            # Layout, ThemeToggle
└── features/
    ├── auth/
    ├── dashboard/
    ├── adaptive-aptitude/
    ├── interview-simulation/
    └── job-recommendation/
```

Adaptive practice still talks to `/api/adaptive-aptitude` via
`features/adaptive-aptitude/api.js` (fetch). Jobs, interview, and dashboard use
`httpClient` (Axios) against the same `VITE_API_BASE_URL`.
