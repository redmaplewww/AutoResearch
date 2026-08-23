# AR-006 Research Workbench Evidence

Date: 2026-08-23

## Scope

This evidence covers the local single-user Next.js research workbench only. It does not claim multi-user authentication, production deployment, live external literature quality, real MD results, or publication readiness.

## Implementation boundary

- Framework: Next.js 16.3.2, React 19.2, TypeScript.
- Next.js 16.3.2 is above the 16.0.7 security fix line required for CVE-2025-55182.
- The browser calls `/backend/*`; Next.js proxies to the existing AutoResearch FastAPI.
- E0 preview records are excluded from submitted seed papers.
- localStorage autosave is labeled browser-local and is separate from manuscript revision APIs.
- Gate, blocked state, evidence IDs and human approval remain backend-owned.

## Automated checks

| Check | Exit | Result |
|---|---:|---|
| `npm.cmd run lint` | 0 | ESLint passed |
| `npm.cmd run typecheck` | 0 | TypeScript passed |
| `npm.cmd run test` | 0 | 3 interaction tests passed |
| `npm.cmd run build` | 0 | Next.js production build passed |
| `python.exe -m ruff check src tests` | 0 | Python lint passed |
| `python.exe -m pytest -W error -q` | 0 | 26 backend tests passed |
| `autoresearch.exe doctor` | 0 | five agents, offline-safe runtime and stores healthy |
| Project-to-Act `--validate` | 0 | managed ledger valid, zero issues |
| `node .ai-team/check.mjs --base main` | 0 | AR-006 handoff valid, 10/10 functional acceptance |

The interaction tests cover stage navigation and empty-state recovery, E0 paper questions remaining unresolved, and manuscript edits being persisted only to browser storage.

## Real local boundary

- FastAPI listener: `127.0.0.1:8310`, isolated database and paper-project path under ignored `var/ui-pilot/`.
- Frontend production server: `127.0.0.1:3106`.
- Health state observed in the rendered UI: `API 0.2.0.dev0`.
- A real local `/projects` + `/runs` journey returned HTTP 201 with run `run_f9c5342b231b494802`, terminal business status `blocked`, lifecycle `waiting_evidence`, and one evidence ID.
- This is a passing fail-closed software journey, not a successful research result.

## Visual and responsive checks

| Viewport | Horizontal overflow | Result | Screenshot |
|---|---:|---|---|
| 1440×1000 | 0 px | three-pane workbench and evidence inspector visible | `evidence/ui/ar006-workbench-wide.png` |
| 1440×1000 | 0 px | manuscript outline/editor/revision/inspector visible; local save label observed | `evidence/ui/ar006-writer-wide.png` |
| 390×844 | 0 px | rail hidden, bottom stage navigation visible, editor width 360 px | `evidence/ui/ar006-writer-mobile.png` |

Browser interaction also verified that the mobile stage navigation changes the active workspace and that the production build has no Next.js development overlay.

## Remaining boundaries

- The current backend does not expose project-wide paper/manuscript/review list endpoints, so the UI can show full paper metadata only for local candidates or records returned during the active run.
- External connector quality, licensed full-text rendering, streaming run events, authentication, collaboration and production hosting remain unverified.
- The screenshot manuscript content is a browser-local draft and remains blocked from release.
