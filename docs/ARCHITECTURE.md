# Studio 7 architecture

The Python service owns the SQLite connection, the project JSON documents and the jobs table. A file lease protects each data directory. A reentrant lock serializes API mutations and thread transitions. HTTP binds to 127.0.0.1 and checks Host, Origin, nonce and request length. The CLI finds the port via v7.port and checks the service identity before sending project information. No browser tab is necessary.

| Layer | Location | Responsibility |
|---|---|---|
| Shared workflow | studio.py | Projects, scheduling, dependency checks, policy, approvals, recovery, Git and HTTP |
| Coordinator | engine7.py | Stage plans, checkpoint cursor, context, independent exec processes and evidence |
| Harness | harness.py | Fingerprints, risk signals, budgets, discovery, revision trust and test outcomes |
| Intelligence | codemap.py, audit.py | Incremental AST and approximate JS extraction, Graphify adapter, bounded inventory |
| Clients | vikash.py, index.html | Terminal, offline lease client, dashboard, command palette and polling |
| Preview | preview7.py | Static file allowlist and trusted FastAPI / Vite launch adapters |
| Test boundary | verify.py, fixture_server.py, smoke7.py, ui-check.mjs, browser7.mjs, browser_check.py | Temporary data, simulated provider and real local tooling |

## Data flow

A request identifies a project and task. A job reservation and the task lock are persisted before starting the thread. One global worker runs at a time. Each stage receives an execution ID. Its parent is the previous stage or the job ID. Immutable evidence files live under Evidence/PROJECT. The last 300 event summaries remain in each project and older entries roll into monthly Events files. Project graphs remain per-ID JSON with schema 7 invalidation. SQLite retains history and compact UI projections. Review disk use periodically.

The source fingerprint includes project files beyond graph coverage, such as lock files, tests and instructions. The exclusion list is in harness.py. Changes invalidate trust and approval. The graph indexes supported source only. Local analysis never imports project modules. Executable checks require a trusted selection or explicit legacy check action.

## Boundaries

The CLI and web interface use the same API. Offline maintenance acquires the same service lease directly. No separate project catalog or model API is introduced. Native subagent tools are disabled for managed workers. Separate Codex exec calls provide attributable review and QA when authorized. The controller does not inspect private provider state. Local browsing and deterministic checks remain available without a Codex account.

See KNOWN-LIMITATIONS.md for trust, scaling, telemetry and recovery boundaries.

