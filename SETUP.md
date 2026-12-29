# Studio 7.2 setup

Run .\Validate-Studio.cmd in this folder from normal PowerShell before starting real work. This needs Python 3.11 or newer, Git, Node, Graphify and Playwright Chromium for full coverage. No elevated permissions, live provider or embedding download are required. Set VIKASH_INTELLIGENCE only to a private directory outside every project.

Read docs/TERMINAL-GUIDE.md and docs/KNOWN-LIMITATIONS.md first. Run .\vikash.cmd doctor in PowerShell. Use .\Start.cmd for the console-hosted service or .\Install.cmd for optional per-user registration. Studio 7 supports the tested Python 3.11.4 and offline uv fallback. Use a normal terminal for local HTTP tests. Keep one worker and never launch nested model jobs for setup. See docs/VERIFICATION.md.

