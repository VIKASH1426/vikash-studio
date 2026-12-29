# Verification and evidence

Use vikash discover or Testing → Discover checks. Commands are selected by fixed identifiers. Review code, dependencies and package scripts before granting trust. Trust binds the selected arguments and source fingerprint. New revisions require new permission. The previous explicit unittest, node and browser settings remain available as manual actions. A saved profile takes precedence. Only verified code should execute with user permissions outside the Codex sandbox.

Discovery looks for pytest, unittest, Ruff, Node tests, Vitest, Jest, TypeScript, ESLint, Playwright, verify.py, browser_check.py and a fixed set of npm scripts, including common API, database, integration and end-to-end test names. Extend harness.discover with reviewed argument arrays for other adapters. No command strings from a dashboard form are evaluated. A script's name alone does not establish coverage. API, database, permission and concurrency scenarios require actual test cases in the selected suite.

| Evidence status | Meaning |
|---|---|
| PASS | Successful process with recognized positive functional test evidence |
| FAIL | Compilation error or failed command |
| BLOCKED | Missing current trust, timeout, stop or authorization problem |
| UNTESTED | Explicit empty suite |
| UNAVAILABLE | Missing runner or previously selected command |
| SKIPPED | Recognized skipped tests prevent full certification |
| STALE | Source differs from verified files |
| PARTIAL | Compilation only, static-only checks, or unrecognized positive result |

The legacy gate labels use Pass, Fail, Partial or Pending in some views. Skipped suites map to Partial. Pending asks the owner to run a configured suite. Per-command results, exit code, duration, redacted output and log paths are in execution evidence. Commands have a 180-second limit and approximately 8 MB output cap. A single long line is redacted and truncated. A source mutation during tests invalidates the run. Existing recognized test files are fingerprint-protected against changes at the approval gate. They are not physically read-only.

## Studio regression commands

Run from the source directory in a normal local terminal. All fixtures use temporary homes.

- python verify.py
- node ui-check.mjs PATH_TO_PYTHON
- python browser_check.py
- python smoke7.py

For restricted environments also run **node ui-check.mjs PATH_TO_PYTHON --pipe** and **node browser7.mjs**. The latter uses Node with Playwright from the Python installation and a real Chromium process. It routes test requests to the fixture API over standard I/O. This checks rendering and business logic independently of live TCP connectivity. The fixture server refuses provider dispatch and external linked paths. The normal network tests still report failures when loopback is unavailable.

