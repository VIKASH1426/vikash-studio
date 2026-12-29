# Agent routing

The scheduler treats an actual independent execution as a distinct Codex exec process. Native subagent tools are disabled with --no-subagents so the controller can assign each stage its own limits, parent, outcome and revision. This choice follows the installed CLI help and the [Codex exec interface](https://developers.openai.com/codex/noninteractive/). The local feature list reported the older multi_agent flag as deprecated and multi_agent_v2 disabled. Native delegation is not validated here.

| Risk | Default work |
|---|---|
| TRIVIAL | Builder and verification |
| LOW | Builder and verification |
| NORMAL | Builder and verification, plus QA for selected workflow or UI features |
| COMPLEX | Architecture, builder, checks, review and QA |
| HIGH | Architecture, independent test design, builder, checks, review, QA and written owner acceptance |

Browser QA joins relevant QA routes. Thorough adds review and QA even for small changes. Balanced adds QA to normal changes. A matching trusted profile runs a pre-change baseline. Failed baselines stop for inspection. The controller revisits affected paths and data, access-control and API signals after edits. Escalated stages may run after implementation when risk was discovered late. There is no parallel mutation.

Mira supports product discovery. Dev covers requirements and test design. Lead owns architecture and integration. Arun covers backend and database work. Nila covers frontend and browser checks. Sam reviews code. Kai covers learning and independent functional checks. Documentation and maintenance are builder responsibilities when selected. Role assignment can be changed on backlog tasks. A single role never implies a second execution.

Review and QA are read-only, receive the original goal and separate context, and must return a verdict with evidence. They do not receive the builder's conclusion. Read-only limits may prevent application startup or browser actions. A blocked check remains incomplete. Independent outcome parsing checks a verdict and accompanying text. It cannot establish the factual accuracy of a model report.

Managed workers receive no-delegation instructions and a recursion marker that the CLI checks. This is a procedural boundary for arbitrary shell commands. It does not prevent every possible process invocation by hostile code. No dashboard action accepts a shell command to execute.

