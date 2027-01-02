# HOLO

<p align="center">
  <img src="assets/banner.png" alt="HOLO — Claude Code Plugin: a disciplined four-step loop (discuss, land, review, ship) for AI-paired work" width="100%">
</p>

<p align="center">
  <a href="https://github.com/LeanderLXZ/holo/releases"><img src="https://img.shields.io/badge/version-v2.5.0-blue" alt="Version"></a>
  <img src="https://img.shields.io/badge/Claude%20Code-plugin-7857ED" alt="Claude Code Plugin">
  <a href="LICENSE"><img src="https://img.shields.io/github/license/LeanderLXZ/holo?color=blue" alt="License: MIT"></a>
</p>

HOLO is a Claude Code plugin that pairs an on-disk AI working-memory framework with a workflow skill suite — the two together make AI-paired sessions resumable across days, weeks, and maintainers.

HOLO turns Claude Code into a structured engineering loop. Every
change moves through **discuss → land → review → ship**. Discuss ideas
in chat and record the decisions you want future sessions to pick up.

<p align="center">
  <a href="#-features">Features</a> ·
  <a href="#-quick-start">Quick Start</a> ·
  <a href="#-initialize-a-project">Initialize</a> ·
  <a href="#-skills--commands">Skills &amp; Commands</a> ·
  <a href="#-engineering-loop">Engineering Loop</a> ·
  <a href="#-configuration">Configuration</a>
</p>

---

## ✨ Features

- 🎓 **Knows your project inside out**<br>
  HOLO builds a genuine understanding of your requirements, architecture, and
  roadmap and keeps it current, so it reasons like a seasoned engineer who's
  been on the team for months — not a newcomer you brief from scratch each time.
- 🧠 **No forgetting, no drift**<br>
  A purpose-built set of on-disk memory files — context, decisions, conventions,
  current state — is re-read at the start of every session, so the AI resumes
  with the full picture days or weeks later, and won't drift off it mid-session.
- ✂️ **No over-engineering**<br>
  The AI pushes back instead of building whatever's asked — it questions whether
  a step is even needed, reaches for the simplest approach, and resists "while
  I'm here" rewrites, so you get the change you wanted, not a gold-plated one.
- 🔄 **Professional, repeatable processes**<br>
  Each skill follows its own well-defined, professional process and applies it
  the same way every time, so the AI works predictably — consistent quality and
  working state run after run, not a different improvised approach each time.
- 🧩 **Flexible, composable workflow**<br>
  The skills are building blocks you mix and match to fit how you work and the
  size of the job — from a quick one-line fix to a sweeping, multi-file change —
  so your workflow stays flexible while every task still lands as expected.
- 📒 **Traceable decisions**<br>
  Record chosen plans, changes and reviews so future sessions can retrace
  what happened and why. Exploratory discussions stay in chat.
- 🤝 **Multi-agent collaboration**<br>
  For anything big — a deep review, a whole-repo audit, a large cleanup — HOLO
  splits the work across several AI agents that run in parallel and cross-check
  each other, landing it faster and more thoroughly than one agent alone.

---

## 🚀 Quick Start

### 1. Install

In Claude Code:

```
/plugin marketplace add https://github.com/LeanderLXZ/holo.git
/plugin install holo
```

### 2. Initialize a project

From inside a new or existing project (details under
[Initialize a Project](#-initialize-a-project)):

```
/holo:init
```

### 3. Update

When a new plugin version ships, in Claude Code:

```
/plugin marketplace update holo
/reload-plugins
```

Then, inside each project that uses holo, sync any template / skills drift
from the new version:

```
/holo:update
```

---

## 🏗️ Initialize a Project

`/holo:init` (see [Quick Start](#-quick-start)) detects current state, copies
the template (silent for new files, interactive `keep` / `overwrite` / `merge`
for conflicts), asks a Step 0 language question plus three rounds of setup
questions and one opt-in notification offer, and verifies that no `<...>`
placeholders remain.

### What it asks

| Step / Round | Questions | Skippable? |
|---|---|---|
| Step 0 — Language axes (asked first) | `content_language` (disk-bound output) · `conversation_language` (AI ↔ user turns) | No — drives every subsequent skill |
| Round 1 — Project basics | project name · 1–2 sentence project goal · main branch · timezone (Q2's answer fans out to the description of a new README + `plugin.json` description + `ai_context/project_background.md §Goal`) | No — required for skill bookkeeping |
| Round 2 — Top-level directory classification | which directories are **source** / **data-contract** / **example-artifact** / **do-not-commit** | Conditional — only asked when extra directories exist (empty / standard skeleton → round skipped automatically) |
| Round 3 — Doc bootstrap (`architecture.md` + `requirements.md`) | per file: **Auto-scan project** / **Manual input** / **Skip for now** | Yes via "Skip for now" — leaves `_(none yet — ...)_` markers in those files for progressive fill later |
| Email notification offer | mail job events to you? — on **Yes**, your address | Yes — off by default; `/notify-setup` turns it on any time later |

The two language axes shape every later skill invocation:

- **`content_language`** — what language the AI writes to disk
  (`ai_context/` / `docs/` / `logs/` / commits / README / new code
  comments). Default `en`; accepts any ISO 639-1 code.
- **`conversation_language`** — what language AI ↔ user turns use.
  Default `auto` (per-turn match the user's last message); accepts
  `auto` or any ISO 639-1 code.

### What you get

```text
your-project/
├── CLAUDE.md                    # Claude Code entry point (auto-loaded each session)
├── AGENTS.md                    # Mirror of CLAUDE.md for Codex / Cursor / other runtimes (only if you opt in)
├── .agents/skills/              # Copy of the skills for those runtimes (Codex needs this for both flow modes)
├── README.md                    # Starter README for your project (placeholders filled in by /holo:init)
├── .gitignore                   # Sensible defaults for this scaffold
├── ai_context/                  # Cross-session memory — read at every session start
│   ├── README.md                  # Index of ai_context/ (fast project follow-up reference)
│   ├── instructions.md            # Read-order for ai_context/ at session start
│   ├── conventions.md             # Cross-file alignment table + writing rules
│   ├── project_background.md      # Why this project exists — goals, scope, stakeholders
│   ├── requirements.md            # Mirrors docs/requirements.md (lockstep)
│   ├── architecture.md            # How the system is built — modules, boundaries, key design
│   ├── decisions.md               # Decisions index — 1–2 lines per entry, points into docs/decisions.md
│   ├── handoff.md                 # Current state + next steps + user preferences (3-section table layout)
│   └── skills_config.md           ★ Per-project anchors read by skills — see §Configuration
├── docs/
│   ├── requirements.md            # User-facing functional spec
│   ├── decisions.md               # Full decision entries ("why") — read on demand, indexed by ai_context/decisions.md
│   ├── todo_list.md               # Planned-but-unfinished engineering tasks
│   ├── todo_list_archived.md      # Completed / abandoned (slim)
│   └── architecture/              # Formal architecture documents
└── logs/
    ├── change_logs/               # per-change activity logs (Type: GO = PRE/POST/REVIEW from /go; Type: DO = single-segment from /do)
    └── review_reports/            # Whole-repo audits (one file per run)
```

Files marked ★ are the active surfaces every skill touches every day;
the rest of `ai_context/` is read-once-per-session memory the AI relies
on for cross-session continuity.

---

## 🛠️ Skills & Commands

holo ships two distinct entry kinds. **Commands** use the `/holo:`
prefix and operate on the plugin itself. **Skills** are invoked by
bare name and run inside your project. Full documentation for each
entry lives in its source file under [commands/](commands/) or
[skills/](skills/).

### Skills

**Workflow — the daily plan-to-ship pipeline:**

| Skill | Purpose |
|---|---|
| [`/plan`](skills/plan/SKILL.md) | Lock the current message into discuss-only mode. |
| [`/plan-team`](skills/plan-team/SKILL.md) | Ask independent planners to investigate the same question without edits and discuss one recommendation. |
| [`/do`](skills/do/SKILL.md) | **Lightweight** in-place edits for simple, small-scope changes. |
| [`/go`](skills/go/SKILL.md) | **Full-flow** plan-to-ship ceremony for multi-file changes or anything touching `docs/` / `ai_context/`. |
| [`/go-team`](skills/go-team/SKILL.md) | Land one change with independent subscription research before the PRE log and a fresh multi-model review after implementation and docs. |
| [`/flow`](skills/flow/SKILL.md) | Run a list of todos **unattended**: all questions once at the start, a fresh `/go` session per todo in the background, one report of everything left for you. Claude Code or Codex. |
| [`/flow-team`](skills/flow-team/SKILL.md) | Run the same queue with `/go-team` and independent advice on meaningful leftovers. |
| [`/commit`](skills/commit/SKILL.md) | Drive-by commit of the current working tree, with safety-net checks. |
| [`/push`](skills/push/SKILL.md) | Fast-forward push the current branch to its remote. |
| [`/forward`](skills/forward/SKILL.md) | Merge the current branch into one or more sibling branches. |
| [`/todo-add`](skills/todo-add/SKILL.md) | Register a just-decided item into `docs/todo_list.md`. |
| [`/update-docs`](skills/update-docs/SKILL.md) | Land conversation narrative into `ai_context/` + `docs/` files. |
| [`/compress-ai-context`](skills/compress-ai-context/SKILL.md) | Prune stale + compress bloated entries across `ai_context/` (sentinel-aware, coordinator + scatter-gather, snapshot-on-plan-freeze, multi-axis verify + rollback ask). |
| [`/save-chat`](skills/save-chat/SKILL.md) | Save the current (or a chosen slice of the) conversation to `logs/chats/` as a self-contained HTML. |
| [`/notify-setup`](skills/notify-setup/SKILL.md) | Turn opt-in email notifications of job events on or off for this project, set the recipient, send a test mail. |

**Review — audit your work:**

| Skill | Purpose |
|---|---|
| [`/post-check`](skills/post-check/SKILL.md) | Re-validate the last `/go` against its PRE log. |
| [`/full-review`](skills/full-review/SKILL.md) | Whole-repo alignment audit. |
| [`/full-review-team`](skills/full-review-team/SKILL.md) | Get independent whole-repository audits, a fresh evaluation and one report. |
| [`/check-review`](skills/check-review/SKILL.md) | Re-validate a stored review report against current state. |
| [`/fix`](skills/fix/SKILL.md) | Triage findings from `/post-check`, either full audit or `/check-review` into fix / todo / skip buckets; delegate fixes to `/go` or `/do`. |

**Inventory — read-only views:**

| Skill | Purpose |
|---|---|
| [`/todo-check`](skills/todo-check/SKILL.md) | Render the `docs/todo_list.md` index. |
| [`/branch-inventory`](skills/branch-inventory/SKILL.md) | Group all local + remote branches by lifecycle bucket. |
| [`/recent-activity`](skills/recent-activity/SKILL.md) | Reverse-chronological timeline of recent project activity. |
| [`/monitor`](skills/monitor/SKILL.md) | Periodic progress report for declared background processes. |
| [`/run-prompt`](skills/run-prompt/SKILL.md) | Load a prompt file and execute its body as the current task. |

**Visualization — diagram generation:**

| Skill | Purpose |
|---|---|
| [`draw-diagram`](skills/draw-diagram/SKILL.md) | Draw polished diagrams — flowcharts, pipeline / process, agentic-loop, state-machine (`dark` / `light` / `mono-print` themes; SVG / PNG / HTML outputs). |

> `draw-diagram` is also published as a standalone plugin — for full details see **[holo-diagram](https://github.com/LeanderLXZ/holo-diagram)**.

### Commands

| Command | Purpose |
|---|---|
| [`/holo:init`](commands/init.md) | Materialize the project skeleton into the current directory. |
| [`/holo:update`](commands/update.md) | Surface structural drift introduced by a plugin upgrade. |

---

## 🤖 Engineering Loop

Three interlocking pipelines drive the daily cadence — **planning** what
to do next, **implementing** a single change, and **reviewing** after
a batch lands.

### (a) Planning pipeline

Decide what to do next, or retire ideas that won't make the cut:

<p align="center">
  <img src="assets/planning-pipeline.svg" alt="holo planning pipeline" width="95%">
</p>

Use `/plan` to talk a question through with your current agent. For
independent perspectives, try `/plan-team How should offline edits sync when two
devices reconnect?` Both commands end at discussion. Use `/todo-add` separately
to queue the result for `/go`, or `/update-docs` to record it.

Claude Code, Codex and AGY can each host. Use Python 3.10+ and sign in
to the subscription clients you have. Gemini uses AGY. The runner never
falls back to direct APIs or keys. You can use one, two or all three.
If none are available, the host continues locally.

An explicit `/plan-team` request starts all available subscription clients
at the selected tier without a setup step. Each planner receives the
same brief and can independently inspect the project and Git history,
research public sources and delegate read-only work. A fresh
evaluator can check the same evidence before comparing shuffled
anonymous proposals. Your host sees one recommendation and its
trade-offs, checks it against your goals and makes the final decision.
Each team skill shows remaining subscription percentages by window at
the start and end. Unavailable readings show as unknown. You can exclude
providers or skip balances. Flow handles readings for the whole run,
including nested team work. The latest reading also appears in the
opt-in completion email.

**Project access is on by default.** HOLO instructs each client to
investigate without making changes. It starts ordinary sessions and
leaves sandbox selection to the client. A client may have write access.
With project access, team skills include a short sample of relative
paths in the shared brief so clients can find files. Participating
providers can receive project content, including hidden,
ignored or untracked files. Use trusted
clients and projects. HOLO keeps no proposal files. Client histories and
provider retention policies still apply.

Add limits in your own words. Combine them as needed.

| Add to your request | Effect for this meeting |
| --- | --- |
| “Only use Claude and Codex” | Skip Gemini, including its balance checks. |
| “Don't investigate the project” | Give planners the brief and public sources. Local configuration still applies. |
| “Don't search the web” | Keep subscription planning and skip external research. |
| “Local only” | Skip external clients, quota checks and remote research. |

The meeting saves no preferences. Existing restrictions still apply.
Potential extra charges for Fable require explicit approval.

### (b) Implementation pipeline

Land a single change from queue to remote:

<p align="center">
  <img src="assets/implementation-pipeline.svg" alt="holo implementation pipeline" width="95%">
</p>

`/go` lands a finalized entry and archives it. For independent perspectives
at both ends of the same change, try
`/go-team Implement offline sync. Only Claude and Codex, no web research.`

`/go-team` uses the subscription clients, access defaults, balances and
plain-language limits described above. Each available client researches
the same task before the plan is logged. After implementation, checks and
documentation, fresh sessions review the actual changes. In each round
a new evaluator checks anonymous results. The host decides what lands
in one local commit. Only the host and its assigned implementers edit.
Ordinary `/go` does not start these subscription rounds.

Both workflows fix verified regressions and worthwhile low-risk issues,
then recheck affected behavior. Speculative suggestions stay out of the
summary. Only substantial work that can safely wait merits a TODO offer
at wrap-up. You choose what to register.

For a queue, try `/flow-team T-SYNC T-RECONNECT, no web research`.
Claude Code or Codex runs one `/go-team` per todo. When judgment is
needed, peers consider the remaining issues together in one round.
The fresh close-out session decides what to fix, drop, fold into a
later task or bring to you. You confirm the run once. The final report
groups related issues and keeps decisions, blockers and actions visible.
Use `/flow-team status` to see the runs. Use `/flow-team stop <run>` or
`/flow-team resume <run>` to control one of them. New host sessions
require network access and a signed-in subscription even without peers.

The team skills and both flow modes use your current model and effort.
Specify either or both to override them. Flow keeps the selected pair
on resume. Peers use corresponding models at a supported effort.
Both flow modes use the same full test command and parallelism. The
execution session runs it once. Close-out repeats it only after changes
outside Markdown. No peer runs the suite.

Use `/post-check` for a separate audit and `/fix` to triage its findings.
`/forward` can sync sibling branches before `/push`.

### (c) Review pipeline

After several commits accumulate, audit the whole repo at once:

<p align="center">
  <img src="assets/review-pipeline.svg" alt="holo review pipeline" width="95%">
</p>

Use `/full-review` for a whole-repository audit with your current agent.
For independent perspectives, try
`/full-review-team Pay special attention to retries and recovery. No web research.`
Each subscription client gets the same full scope and may delegate.
A fresh evaluator checks anonymous findings against the project. A single
well-supported finding can outweigh agreement among the other reviewers.

Both modes group symptoms by cause, prioritize practical consequences
and summarize decisions and risks in chat. The host archives one detailed
report in `logs/review_reports/` and commits that file alone when possible.
You can say “leave the report uncommitted” in the same request.
Neither audit runs tests, fixes code or files TODOs. Ask for the full
text in chat when useful. Use `/check-review` to recheck an archive or
`/fix` to triage it. The closing `Report:` line links the summary to all
its findings, including those omitted for brevity.

### Walkthrough

A minimal sequence following the implementation pipeline:

```text
1. /plan                            # discuss the change, no writes
2. /todo-add                        # record the decision into todo_list
3. /go                              # land: edits + cross-file review + commit
4. /post-check                      # verify the result against the PRE log
5. /fix                             # triage findings; delegate to /go or /do
6. /push                            # fast-forward push current branch
```

For small drive-by edits, skip `/plan` and `/go` — edit, then
`/commit && /push`. `/commit` verifies tracking state and writes a
properly-formatted commit, but without the full land ceremony.

---

## ⚙️ Configuration

Most skills read `ai_context/skills_config.md` in your project for
per-project anchors. Missing required header → loud fail. `(none)`
body → graceful skip of the related step. `/holo:init` materializes a
starter `skills_config.md` with every header present and `(none)`
bodies, ready to fill in. Entries for `/go` also apply to `/go-team`.
Both flow modes read Language and Activity sources. Entries for
`/full-review` also apply to `/full-review-team`.

| Section | Used by | Purpose |
|---|---|---|
| `## Background processes` | `/go`, `/forward`, `/monitor`, `/branch-inventory` | pgrep patterns + artifact / log paths so skills detect in-flight long-running jobs on this branch / worktree. |
| `## Protected branch prefixes` | `/do`, `/forward`, `/branch-inventory` | Branch-name prefixes that must not be auto-forwarded or auto-merged. |
| `## Main branch policy` | `/branch-inventory`, `/forward` | Main branch name + invariants on what may live there. |
| `## Do-not-commit paths` | `/commit`, `/go`, `/do` | Project-specific paths that must never be committed, on top of `.gitignore`. |
| `## Source directories` | `/full-review` | Directories holding code — scope for review scans. |
| `## Data contract directories` | `/full-review`, `/post-check`, `/go` | Schema / Protobuf / OpenAPI / Pydantic / SQL DDL directories — scope for contract validation. |
| `## Example artifact directories` | `/full-review`, `/post-check` | Sample-output / fixture directories — scope for example-vs-spec scans. |
| `## Core component keywords` | `/full-review` | Architectural keywords used in component-alignment audits. |
| `## Sensitive content placeholder rules` | `/go`, `/post-check`, `/do`, `/plan-team`, `/full-review-team` | Content to replace with placeholders in artifacts or shared planning briefs. |
| `## Timezone` | every skill that writes a timestamp | Command template producing `YYYY-MM-DD_HHMMSS`. The section body documents a system-tz `date` fallback (declared once so skills do not encode bespoke try/except). |
| `## Language` | every skill that writes output or asks the user a question | Two independent axes: `content_language` (disk-bound output) and `conversation_language` (AI ↔ user turns). |
| `## Activity sources` | `/recent-activity`, `/todo-add`, `/go`, `/do`, `/post-check`, `/full-review`, `/check-review`, `/fix`, `/compress-ai-context`, `/run-prompt` | Paths + filename patterns + per-entry field names for change logs / todo list / archived todo / review reports / prompt sources. |

Each section's body in the generated `skills_config.md` carries inline
documentation of the contract for that section — including the
exceptions to the fail-loud rule (`## Timezone` declares a system-tz
fallback; `scripts/session_branch_check.sh` degrades gracefully when
the section is missing, since it runs before any `/holo:init`).

### Email notifications (opt-in)

holo can mail you when a `/go` run starts, enters a phase, needs you,
completes or fails, and when a `/flow` run is through or held up. It is
off until you turn it on with
[`/notify-setup`](skills/notify-setup/SKILL.md) (or say yes when
`/holo:init` offers it). Two pieces, neither of them in git:

- The `notify` block of `.holo.local.json` in the project root — the switch and your address,
  written by `/notify-setup`; git-ignored, per project, per machine.
- SMTP settings in your environment, set once per machine. Keep them in
  a file only you can read, edited with an editor so the password stays
  out of shell history:

  ```bash
  touch ~/.holo-smtp.env && chmod 600 ~/.holo-smtp.env
  ${EDITOR:-nano} ~/.holo-smtp.env
  #   export HOLO_SMTP_HOST=smtp.example.com
  #   export HOLO_SMTP_USER=you@example.com
  #   export HOLO_SMTP_PASSWORD='<app password>'
  echo '[ -f ~/.holo-smtp.env ] && . ~/.holo-smtp.env' >> ~/.zshenv   # bash: ~/.bashrc
  ```

  Then start a new terminal (or reload your editor) so the agent picks
  them up; `/notify-setup` walks you through this and checks the result.

Subjects follow `[Holo Job] <project> <run_id> <event type>`, so a mail
filter can decide what reaches your phone. Sending never blocks or
fails a run; when a mail cannot go out you get one line in the session.

---

## 📄 License

See [LICENSE](LICENSE).
