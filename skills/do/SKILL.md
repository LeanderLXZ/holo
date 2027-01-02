---
name: do
description: Lightweight landing path for already-discussed changes — single intent, ≤5 files, no PRE log / review; auto-suggests /go when scope grows. Triggers: do / do it / quick edit / quick fix / edit in place / land what we just discussed.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (the LOG file, edited files, new code comments, the commit message) uses `content_language`; user-facing surface (chat prose, `<ask tool>` prompts and option labels, progress entries, the `Plan:` line, status lines) uses `conversation_language`. Code identifiers, file paths, field names, frontmatter keys, structural prefixes (`Step N:`, `LOG:`, `Type:`, `Status:`) and quoted git stdout/stderr stay English. The axes are re-stated where output is produced: **Step 0** (anchor line), **Step 2** (LOG), **Step 3** (commit ask and state line).

# /do — default landing path

Execute per the discussion above. `$ARGUMENTS`, if present, is the focus / slug hint for this round.

`/do` is the default way to land an already-discussed change with a short feedback loop: single intent, ≤5 files, raw edits + one `Type: DO` LOG + an optional commit. It stays light by leaving everything else to other paths:

- **No PRE log, no smoke run, no review, no cross-file alignment pass.** A change that needs them belongs to `/go`.
- **`docs/` and `ai_context/` are off by default.** `/do` edits a file under either only when the user named that file in the discussion, or the whole discussion is about that file. "The docs looked out of date while I was here" is not a reason — bringing docs in line with a change is `/go`'s docs-&-alignment role. The same holds for `ai_context/handoff.md` / `decisions.md` and for `docs/todo_list.md` (no entry move, no Index refresh; todo bookkeeping is `/todo-add` or `/go`).
- **No other skill.** `/do` does not call `/post-check` / `/full-review` / `/commit` / `/update-docs`; its commit is plain `git add` + `git commit`. The one hand-off is the Step 1.1 fork, when the user picks the upgrade to `/go`.
- **No git-environment change.** No branch switch, worktree, stash / pop, background-process probe, or fan-out to other branches. Cross-branch sync is `/forward`, run by the user afterwards.

## Progress

Track the steps so the run cannot lose its place:

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 0 ~ Step 3 before starting (`Step N: <title>`, all `pending`); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`.

**<ask tool>**: Claude → `AskUserQuestion` (max 4 questions per call, batch beyond); other runtimes → list questions + options in the response and let the user answer in one pass.

## Step 0: Load skills config

Read `ai_context/skills_config.md` and apply the contract in its header: file or a required `##` header missing → stop and report what is missing; body `(none)` or empty → skip the related step; a listed path that does not exist → stop and report the drift.

This skill uses: `## Sensitive content placeholder rules` (Step 1.2, only when a `docs/` or `ai_context/` file is edited), `## Timezone` (Step 2 timestamp), `## Activity sources.Change logs.Path` + `Filename time pattern` (Step 2 LOG path), `## Protected branch prefixes` (Step 3.0), `## Do-not-commit paths` (Step 3.2; entries are match patterns; one absent on disk matches nothing — not drift).

Then print one line: `Language axes: conversation_language=<value> · content_language=<value> (source: ai_context/skills_config.md §Language)` — both values verbatim from §Language, the bracketed source in English, the leading words rendered in `conversation_language`. It plants the axes in your own output before Steps 1–3 pile up context.

## Step 1: Plan + modify

### 1.0 Dilution Self-Check

Before the first edit, run `CLAUDE.md` / `AGENTS.md` §Dilution Self-Check as adapted for `/do`: its **Scope check** (exactly what the user asked — no proactive refactor, no "while I'm here" fix) and **Right layer** (the file sits in the right module / layer for this concern) as written there, and, in place of its alignment check, the docs boundary above: would any planned edit touch `docs/` or `ai_context/` without the user having named that file? An answer of "expanding scope", "wrong layer" or "opportunistic docs edit" → stop and ask the user before going on.

### 1.1 Declare the planned modification set

Print one line `Plan: file1 / file2 / file3 / ...` listing every file this run expects to modify, then count them. (`Plan:` may be rendered in `conversation_language`; file paths stay English.) Only files the discussion asked to change count; the Step 2 LOG file is an auxiliary record and does not.

The envelope is **≤5 files**:

- **Count ≤5** → go to 1.2, no ask.
- **Count ≥6** → **<ask tool>**: "Planned modification set has `<N>` files, exceeding `/do`'s lightweight envelope. Choose how to proceed."
  1. **Upgrade to `/go` (recommended)** — hand off to `/go` directly (PRE log + cross-file alignment + review); the user does not have to re-invoke anything.
  2. **Continue with `/do`** — accept the wider scope for this run; files added later do not bring this question back (see 1.2).
  3. **Exit without modifying** — no files touched, no LOG written.

On the answer:

- **Option 1** → print `Planned set is ≥6 files; handing off to /go: <file list>`, then invoke **<skill tool>** for `/go`, passing this run's `$ARGUMENTS` (or a short slug derived from the discussion). The discussion `/do` was invoked on is `/go`'s baseline: it becomes the "Background / Trigger" of `/go`'s PRE log, and `/go` then runs its own flow from its work-location ask. **<skill tool>**: Claude → `Skill("go")`; a runtime without a structured skill tool → print `User: please run /go <slug> next` and stop.
- **Option 2** → go to 1.2.
- **Option 3** → print `/do exited; no files modified` and stop.

### 1.2 Execute modifications

Edit the files per the discussion.

- **A `docs/` or `ai_context/` file in the set** (named by the user, per the docs boundary): apply `## Sensitive content placeholder rules` (skip when `(none)`) and describe the current design only — no `legacy` / `deprecated` / `formerly` / `renamed from` wording (`ai_context/conventions.md §Generic Placeholders`).
- **A file that was not in the 1.1 declaration**: do not re-ask. Edit it only when the change cannot be correct without it, and record it under `## Execution deviations` in Step 2.
- **No mid-flight escalation to `/go`.** The 1.1 fork is the only upgrade point, and it fires before any edit. If the scope widens after the first edit (≥6 files, or cross-file alignment turns out to be needed), finish minimally, or stop and tell the user to re-enter via `/go` — `/do` does not switch paths halfway.

## Step 2: Write the single-segment LOG

> **Protocol owner**: this step defines the `/do` LOG template — `Type: DO`, the single `Status: DONE | BLOCKED` token, the four section names below. `/post-check` does not consume it (it targets `Type: GO` logs only). Renaming any of them needs the lockstep edit in `ai_context/conventions.md §Cross-File Alignment` (row "PRE/POST/REVIEW change-log protocol").

> **Language**: the LOG is a disk artifact → `content_language`, even though `## Motivation` and `## Change list` paraphrase a discussion held in `conversation_language`. Translate the gist; do not carry the discussion's language over. The `LOG:` echo line is user-facing.

- Filename: `<## Activity sources.Change logs.Path>/<.Filename time pattern with slug substituted>` (defaults: `logs/change_logs/` + `{YYYY-MM-DD}_{HHMMSS}_{slug}.md`). Timestamp per the `## Timezone` command template, or its declared fallback when missing or failing. slug = short semantic English name; `$ARGUMENTS` is a hint when given.
- Only this run's log is written. Older logs without a `Type` field stay as they are — no backfill.

```markdown
# {slug}

- **Started**: {YYYY-MM-DD HH:MM:SS} {timezone abbrev per `## Timezone`}
- **Branch**: {work branch at /do entry}
- **Type**: DO
- **Status**: DONE | BLOCKED

## Motivation
{why this change — original user ask, upstream discussion summary in 1–3 sentences}

## Change list
- file: {path} → {change focus, file + line numbers or 1-line diff summary}
- ...

## Verification summary
- {how the change was confirmed correct — e.g. "import has no error", "grep residue = 0", "rendered output matches design"; or explicitly "no automated check — visual review only"}
- ...

## Execution deviations
- {each file Step 1.2 added beyond the Step 1.1 declaration, with a one-line rationale; otherwise "none"}
```

Echo one line: `LOG: logs/change_logs/...md`.

If the write fails (IO error, path not writable, permission denied) → stop and report. The edits stay on disk but the activity record is missing, so Step 3 does not run; the user decides retry / abandon.

## Step 3: Commit ask

> **Language**: this is the first user-facing output after the LOG write. The change summary, the commit question and its labels, and the final state line → `conversation_language`, per the values on the Step 0 `Language axes` line (quoted git stdout/stderr verbatim; `HEAD` / `branch` stay English). The commit message → `content_language`.

### 3.0 Protected branch check

`git branch --show-current` → `<X>`. Compare against `## Protected branch prefixes` (skip when `(none)`). `<X>` matches a prefix `<Y>` → stop: `/do` does not commit on a protected branch. Tell the user which prefix matched, that the modifications + LOG are already on disk, and the way on: `git switch -c <new branch>` takes them along, then `/commit`. `<X>` empty → say in 3.3 that no branch is checked out and the commit would belong to none. A merge or cherry-pick under way (`git status` says so) → stop: the commit would end it under this run's message.

### 3.1 Show the change summary

Run `git status --short` and `git diff --stat HEAD`; print both verbatim in fenced code blocks, so the user sees what is about to be committed before answering 3.3.

### 3.2 Do-not-commit path scan

Check this run's change set + LOG file against `## Do-not-commit paths` (skip when `(none)`); other files in the tree are not committed here. A match → stop: name the path and say that the change to it has to be taken back before `/do` can commit. The user resolves it.

### 3.3 Ask whether to commit

**<ask tool>**: "`/do` modifications written + LOG recorded. Commit now?"

1. **Commit now (recommended)** — this run's change set + LOG file, with a message in the project's existing style.
2. **Skip commit** — leave the working tree dirty; the user commits later (`/commit` or manual `git commit`).

### 3.4 Execute

**Commit now**:

- Stage exactly this run's change set + the Step 2 LOG file and look before you commit, in a call of its own: `git add <files> && git diff --cached --name-only`. Only these → `git commit -m '<message>'` (no `'` in the message). Also a file another session staged → `git commit -m '<message>' -- <files>`, deleted files and old names included, keeps it out. Git ignores the LOG (`git check-ignore -q <LOG>`) → commit without it and say so.
- Message style per `git log --oneline -10` (match the prefix convention, e.g. `<slug>: ...` / `feat(...): ...` / `fix(...): ...`). Modifications and LOG file are **one commit**.
- `git status` to confirm the change set landed, then print `/do complete; commit landed on <branch>; LOG: <path>`.

**Skip commit**: stage nothing. Print `/do complete; modifications + LOG on disk, commit skipped; current branch: <branch>`.
