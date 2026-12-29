# Vikash Studio

[![tests](https://github.com/VIKASH1426/vikash-studio/actions/workflows/tests.yml/badge.svg)](https://github.com/VIKASH1426/vikash-studio/actions/workflows/tests.yml)

A local platform that runs AI coding agents through a controlled engineering workflow: plan, build, verify, review, approve.

![Vikash Studio headquarters](docs/images/home.png)

## Why

A coding agent saying "done" is not evidence. Vikash Studio puts a deterministic controller around the model. The controller decides which roles run, limits the spend, runs the checks itself and refuses approval when the evidence is missing or out of date.

## What it does

- **Routes by risk.** Small changes get a builder and checks. High-risk ones add architecture, independent test design, review, QA and written sign-off.
- **Demands current evidence.** Results are PASS, FAIL, BLOCKED, UNTESTED or STALE. Editing the code after a test run makes that result stale.
- **Controls usage.** Launch caps per project, token targets per task, and a checkpoint before the limit.
- **Isolates work.** Linked projects are changed in a separate Git worktree. It never merges, pushes or deploys.
- **Finds context locally.** A code map plus hybrid search (exact names, SQLite full-text, dependency links and sparse vectors), with no model download.

![Code map](docs/images/code-map.png)

## Architecture

```mermaid
flowchart LR
    You[You: terminal or dashboard] --> C[Controller]
    C --> R{Risk}
    R -->|low| B[Builder]
    R -->|high| A[Architecture and test design] --> B
    B --> V[Controller runs the checks]
    V -->|fail| X[Repair, with limits] --> V
    V -->|pass| Q[Review and QA, when required]
    Q --> O[Your approval]
```

| Layer | Files | Job |
|---|---|---|
| Service | `studio.py` | Projects, scheduling, approvals, Git, HTTP |
| Coordinator | `engine7.py` | Stage plans, checkpoints, model processes, evidence |
| Policy | `harness.py` | Risk signals, budgets, trust, test outcomes |
| Intelligence | `codemap.py`, `intelligence72.py` | Code graph, search, schema view |
| Clients | `vikash.py`, `index.html` | Terminal and dashboard |

Python standard library and SQLite, with no web framework. More: [architecture](docs/ARCHITECTURE.md), [agent routing](docs/AGENT-ROUTING.md), [token economy](docs/TOKEN-ECONOMY.md), [verification](docs/VERIFICATION.md).

## Run it

Needs Windows, Python 3.11+ and Git. Building with AI also needs the Codex CLI, signed in.

```powershell
.\vikash.cmd doctor
.\Start.cmd
```

Choose **Try incident tracker** for a sample project that uses no AI. See [SETUP.md](SETUP.md) and the [terminal guide](docs/TERMINAL-GUIDE.md).

## Tests

`python verify.py` runs 53 tests, and `.\Validate-Studio.cmd` adds terminal, workflow, HTTP and browser checks. They use a **simulated model provider**, so they prove the controller, not the quality of AI output.

## Limits

- Windows only, with one worker at a time.
- Risk detection uses rules and can miss things.
- Project checks run with your user permissions. Only trust code you have read.
- Version 7.2 has not been validated with a live model run. See [known limitations](docs/KNOWN-LIMITATIONS.md).

Built with AI coding agents. I set the requirements, made the design decisions and approved the results.

## Licence

[MIT](LICENSE).
