# Vikash Studio 7.2 on Windows

Use .\vikash.cmd from this directory when vikash is absent from PATH. Standard checks run without AI. Use selftest quick, full, integration or benchmark. The live option prints the plan only. Full results are in validation72-full.json. Run .\Validate-Studio.cmd outside a restricted sandbox for actual HTTP checks.

Select a registered project by ID or run from its root. In the terminal use /intel index, /intel knowledge, /intel search login, /intel dependencies login, /intel schema, /intel report, /intel timeline, /intel solutions or /intel usage. The same commands work as vikash --offline intel search login --project ID with the service stopped. /intel teach report uses local evidence. /explain can use one Codex turn. Check Privacy before granting shared access. The key names purpose, setup, conventions, limitations and stack populate restoration and knowledge views. Use /decisions key=value to approve or update them.

## Start here

Use a normal PowerShell terminal. The source directory is C:\path\to\vikash-studio. Keep this folder in place. No admin rights or PowerShell policy changes are required.

```powershell
Set-Location C:\path\to\vikash-studio
.\vikash.cmd help
.\vikash.cmd doctor
.\Install.cmd
```

Install.cmd appends the folder to your user PATH. Reopen Windows Terminal or VS Code to inherit it. Remove it with .\Install.cmd --remove. If you prefer to use one terminal only, skip Install.cmd and run the following in the Studio directory.

```powershell
$env:Path += ";$PWD"
vikash help
```

The direct equivalent from any folder is python C:\path\to\vikash-studio\vikash.py help. Python 3.11.4 was tested here. The launcher also supports installed offline uv Python 3.12+. Studio itself needs no pip packages.

## Interactive terminal

**vikash** finds a registered folder or offers project selection. **/new NAME** creates a managed project. **/link PATH** connects an existing folder. **/open ID** changes projects without changing your shell directory. Option 4 creates a named idea workspace. **/help** lists commands.

- **OPERATE** is local. Try **/status**, **/tests**, **/verify --trust unittest**, **/changes**, **/map report**, **/agents**, **/history**, **/context** and **/dashboard**. A passing test may still leave the workflow blocked. **/pause** requests cancellation. Plain **/resume** unpauses scheduling. **/resume ID** previews pending stages and asks before dispatch. **/exit** closes the client.
- **DISCUSS** uses independent, read-only Codex executions with Studio-managed continuity. **/discuss How should we structure an expense tracker?** starts a turn. Plain follow-ups now use allowance. **/operate** leaves discussion. **/explain report** requests an explanation of the first matching symbol. **/decisions stack=FastAPI and React** corrects memory. **/decisions stack=** forgets the active key. Prior evidence and superseded values remain local. Never paste secrets.
- **BUILD** starts with **/build GOAL** or **/build** to edit a discussion-derived scope. Review alternatives and remove rejected options before approval. A declined proposal stays in Backlog. **/build --task ID** starts a saved task. **/plan GOAL**, **/review ID** and **/repair ID --criteria "defect"** may also use allowance. **/approve ID --criteria "written evidence"** accepts current work and can advance an approved queue.

Discussion and engineering share the project launch cap. Its initial value is one. **/config --limit 4** authorizes a ceiling of four cumulative launches, including previous starts. **/budget --tokens 250000 --warning 70** sets the per-task checkpoint and warning percentage. Discussion has a separate cumulative bucket with the same configured budget. **/config --level NORMAL --target 6000** sets a soft initial prompt target.

Inspect **vikash usage** with **--breakdown**, **--agents**, **--compare**, **--documents** or **--context**, also available after **/usage**. Missing fields mean unavailable. Estimates use four characters per token. Commands read local state and never request an AI summary.

**vikash backup** writes a deduplicated database snapshot for all projects. Keep its manifest and sibling blocks together. To verify a copy use **python snap71.py MANIFEST_PATH NEW_DATABASE_PATH** from the Studio folder. The destination must be new. Source files and external evidence need separate backups.

## Work from a project folder

1. In a new empty folder run **vikash init**. Studio manages changes in this folder. For a separate directory under Studio data use **vikash init --managed MyProject** and switch to the printed root.
2. In an existing trusted repository run **vikash link**. You can also supply an absolute folder. No files are initialized by link. Check **vikash projects** and **vikash status**. From elsewhere append **--project ID**. **vikash open ID** opens the workspace in the browser and prints the actual working folder.
3. Run **codex login status** to check authentication before using AI. Start **vikash** (also **vikash chat** or **vikash start**). No model runs on startup. See the interactive commands below.
4. Use **vikash build "Add dark mode to the existing dashboard" --wait** to implement a feature. Review the proposed stages. The initial project cap of one Codex start may stop multi-stage work. Increase it only for the starts you authorize, e.g. **vikash config --limit 5**. A declined prompt leaves a backlog item. Use **vikash next** or **vikash build --task ID** to start it.
5. **vikash discover** shows the detected commands, exact revision and saved selections. Review code first. **vikash verify --trust unittest** or **vikash verify --trust pytest,ruff** authorizes selected commands on that revision. Then **vikash verify** reruns saved checks. Use **--task ID** to target a specific build. Without a task it uses the most recent open build or creates a verification task. The exit status is nonzero for incomplete or failed checks. No Studio AI worker starts. Trusted project code has your user permissions.
6. **vikash agents** shows recorded executions and **vikash status** shows the current stage. **vikash history --task ID** includes handoffs and evidence paths. **vikash pause** requests stop and cancels queued approvals.
7. Use **vikash usage**, **vikash usage --task ID** and **vikash budget**. The project override **vikash budget --tokens 1500000** applies per task. Zero returns to risk defaults. **vikash config --depth Balanced** changes optional depth. Economy is the default.
8. **vikash map** or **vikash map incident** lists matching symbols. Use Code Map in the dashboard for interactive exploration. **vikash memory** inspects the project inventory. **vikash memory "Keep API pagination stable"** adds a dated note.
9. **vikash checkpoint ID** saves a revision marker on an idle task. **vikash resume** unpauses scheduling. **vikash resume ID --wait** continues recorded pending stages after integrity checks. It uses a fresh Codex process if an agent is needed. See WORKFLOW.md for changed files and interrupted work.
10. **vikash approve ID --criteria "Checked the two regression scenarios"** accepts current evidence. **vikash reject ID --criteria "Missing empty state"** sends it back for revision. Neither merges Git branches.
11. **vikash dashboard** opens the local service. Closing a browser tab leaves the service running. **.\Start.cmd** in the Studio folder runs it in a console or opens an existing V7 instance. Ctrl+C in the hosting console requests shutdown. For a client-launched hidden service, use **vikash shutdown** or the idle shutdown control in Settings.

## Additional operations

| Command | Behavior |
|---|---|
| vikash task "Validate titles" --role Arun | Add backlog work only |
| vikash next | Propose the first ready backlog task by priority |
| vikash plan "Build a local incident tracker" | Submit a read-only planning task |
| vikash approve ID --expand | Accept a valid plan and create sequential prerequisites |
| vikash inspect "Explain validation with source references" | Spend one read-only Codex start |
| vikash review ID | Independent read-only reviewer on a build |
| vikash repair ID --criteria "Fix the failing blank input regression" | Target a specific defect |
| vikash rebuild ID | Explicit new attempt against current files |
| vikash preview / vikash preview stop | Serve a static index.html on an ephemeral loopback port or stop it |
| vikash preview fastapi / vikash preview vite | Request a trusted main.py app via installed uvicorn or an installed Vite server. Review the command first. Startup and readiness are separate. Stop before another build. |
| vikash config --mode L2 --minutes 15 --model MODEL | Set autonomy, timeout and optional model ID |
| vikash config --mode L0 | Disable AI starts |
| vikash help | List commands and options |

The command **--yes** skips an interactive confirmation. Use only for a reviewed action. **--request** accepts a stable 16–64 character alphanumeric or hyphen key on dispatch for an existing task. A key never authorizes another task. Avoid passing secrets in terminal arguments, notes, tests and source.

## Standalone Codex

Opt in from the exact linked project root with **vikash integrate --yes** while Studio is running. This exclusively creates .codex/hooks.json and refuses an existing file. Inspect the file, review hook trust inside Codex and follow your normal repository review process before committing anything. Remove only the generated file to opt out. Worktrees need their own available configuration. Studio must be reachable for external events. No hooks are installed globally. Existing AGENTS.md files stay untouched. An optional project instruction you can append is “Use vikash status for Studio context outside managed workers. Never dispatch Studio or Codex jobs from an agent.”

The observer records SessionStart, Stop, Interrupt and SessionEnd with a shortened hashed identifier. It does not record prompts, tool arguments, token totals or delegation. Hook operation on this machine awaits live validation. See [Codex hooks](https://developers.openai.com/codex/hooks/) and [noninteractive exec](https://developers.openai.com/codex/noninteractive/).

## Troubleshooting

- If loopback is blocked and no service holds the database lease, use **vikash --offline status**, **vikash --offline discover**, or **vikash --offline verify**. Offline mode also supports init, link, projects, history, agents, usage, map, memory, task, checkpoint, config and budget. It cannot run models, control a running service, preview, or accept work. It acquires the normal exclusive lease and reconciles interrupted jobs.
- If Studio 6 still owns the data directory, close its console normally when idle. Never delete a lock file or kill an unknown process. For diagnostics run **python studio.py --no-browser**. Use the same VIKASH_HOME and VIKASH_PORT in both terminals. If a different service occupies 4786, choose an unused loopback port before starting Studio.
- Missing login or invalid configuration blocks managed jobs. Use the official interactive Codex login with ChatGPT. No API key is needed. Do not copy authentication files.
- A linked non-Git project can be browsed and mapped. To enable worktrees, inspect the directory and deliberately run **git init** there, review exclusions, stage only intended files and create the first commit yourself. A dirty checkout needs human reconciliation. No automatic commits or stashes.
- If a human changed the active workspace, inspect Changes and files. Copy the current stamp from **vikash discover** and supply **--ack STAMP** to the intended build or repair. This is consent to work on that revision.

