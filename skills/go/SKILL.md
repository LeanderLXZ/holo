---
name: go
description: Heavyweight plan-to-ship path (PRE log → implement → verify → docs & alignment → review → ship) for multi-file / cross-file changes. Triggers: go / full /go / this change needs review / spans multiple modules / heavyweight landing.
---

> **Language**: per `ai_context/skills_config.md §Language`.
>
> | Surface | Axis |
> |---|---|
> | disk-bound output — PRE/POST log, docs, ai_context, code / skill / config edits, commit message | `content_language` |
> | user-facing — chat prose, `<ask tool>` prompts + labels, progress entries, Strategy / findings / state lines | `conversation_language` |
> | code identifiers, file paths, field names, frontmatter keys, structural prefixes (`Step N:` / `LOG:` / `PRE` / `POST` / `Status:` / `REVIEWED-*`), quoted tool stdout/stderr | stay English |
>
> Late in a long run this block is far behind you, so the axis values are re-stated at **Step 0**, **Step 1**, **Step 5**, **Step 6** and the end of every sub-agent brief.

# /go — heavyweight landing path

Execute per the discussion above. `$ARGUMENTS`, if present, is the focus of this change.

Seven steps, one role each: **Step 0** work-location · **Step 1** PRE-log registration · **Step 2** implement · **Step 3** verify · **Step 4** docs-&-alignment maintenance · **Step 5** review · **Step 6** ship. Other skills cite these roles, not the numbers.

**The PRE log on disk is the anchor of the run.** After a context compaction, or when unsure what was planned, re-read it (and this file) before continuing.

## Progress

Track the steps so a long run cannot lose its place:

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 0 ~ Step 6 before starting (`Step N: <title>`, all `pending`); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`.

**<ask tool>**: Claude → `AskUserQuestion` (max 4 questions per call, batch beyond); other runtimes → list questions + options in the response and let the user answer in one pass.

## Notifications

Opt-in email reporting of this run's state — off unless the project has `.holo.local.json` (written by `/notify-setup`). **<notify>** = `${CLAUDE_PLUGIN_ROOT}/skills/notify-setup/scripts/holo_notify.py`; when `${CLAUDE_PLUGIN_ROOT}` is unset, `.agents/skills/notify-setup/scripts/holo_notify.py` in the project, else the same path under the installed plugin root. Script not found → skip every emit silently.

At each point in the table run `python3 <notify> emit --type <type> --run-id <PRE log filename without .md> --phase <phase> --result "<one short sentence>"`. Add `--task-id <T-ID>` when this run serves a todo entry, `--action "<what the user must do>"` on `needs_human`, and `--agent` / `--model` / `--effort` with what you actually know about yourself — omit what you do not know, never guess.

| `--type` | When | `--phase` |
|---|---|---|
| `started` | Step 1, once the PRE log is on disk | `pre` |
| `phase` | on entering Step 3 / Step 5 / Step 6 | `verify` / `review` / `ship` |
| `needs_human` | the run stops to wait for the user after `started` and before its terminal event (a "stop and report", a decision that is not yours to take) — emit before stopping | current phase |
| `completed` | Step 6b, after the commit lands with `Status: DONE` — on the stash path only after 6c's `git stash pop` succeeded; a failed pop is a `needs_human` | `ship` |
| `failed` | Step 6a writes `Status: BLOCKED`, or the run is abandoned after `started` | current phase |

- Events are transitions of the run, each emitted once. **The end of a reply is not an event and is not completion.** The Step 0 ask and the Step 6c worktree question are not `needs_human`: the run has not started, or has already ended.
- The script never fails the run — it always exits 0, writes no file and prints one `notify:` line. `notify: off` → skip the remaining emits of this run, silently. `notify: not sent (…)` → relay it once, then skip the remaining emits (a missing setting does not change mid-run). `notify: send failed (…)` → relay it in one line and keep emitting.
- `--result` is disk-bound → `content_language`; no log excerpt, code or secret goes into it. The contract is owned by the script — `python3 <notify> --help` (event types, mail shape), `python3 <notify> emit --help` (flags).

## Step 0: Setup — load config + lock work location

**0a — Load skills config.** Read `ai_context/skills_config.md` and apply the contract in its header: file or a required `##` header missing → stop and report what is missing; body `(none)` or empty → skip the related step; a listed path that does not exist → stop and report the drift.

This skill uses `## Background processes` (artifact / log entries are run-time outputs; one absent on disk means no output yet — not drift), `## Do-not-commit paths` (entries are match patterns; one absent on disk matches nothing — not drift), `## Timezone`, `## Sensitive content placeholder rules`, `## Data contract directories` and `## Activity sources`, each named where a step uses it.

**0b — Lock the work location.** Contract of `/go`: **Step 0 asks once** (work location, plus an extra check if any); **Steps 1–5 never ask mid-run**; **Step 6** may ask once more (worktree follow-up). `/go` never switches branch on its own — that is the user's pick here.

- `git branch --show-current` → current branch `<X>`; `git status --porcelain` → clean / dirty; probe per `## Background processes`. Merge into one line `<dirty summary / associated process P>`.
- **Orphan-stash probe**: `git stash list | grep -F "/go autostash"` → `<stash-orphan-count>` (default 0).
- **<ask tool>**, one call (prompts + labels in `conversation_language`): the work-location question (options by clean / dirty), plus the extra-check question below when there is one.

**Clean path** (working tree clean, no associated processes) — "Current branch is `<X>`. Please choose `/go`'s work location."

1. **Execute in place on current branch `<X>` (recommended)** — edits / PRE log / commit all land on `<X>`.
2. **Switch to a specified branch then execute** — branch name required; `git checkout`, not a worktree (follow-up below).
3. **Execute in a separate worktree** — branch name required; enters worktree follow-up.

**Dirty path** (working tree dirty or associated process) — "Current branch is `<X>`; working tree detected `<dirty summary / associated process P>`. Please choose how to handle it." When `<stash-orphan-count>` > 0, prepend: `⚠️ Detected <stash-orphan-count> existing "/go autostash" entr(y/ies) from a previous crashed run; consider \`git stash drop\` / \`git stash pop\` before re-stashing (option 4 pushes another on top).`

1. **Commit current WIP progress, then execute `/go` (recommended)** — one WIP commit under `/commit`'s safety-net scan (Step 6's own scan still runs later). Default subject `wip: <X> snapshot before /go`, overridable by `$ARGUMENTS`. Stay on `<X>`.
2. **Execute `/go` directly without handling** — the uncommitted changes commit together with this change (user confirms intended).
3. **Execute in a separate worktree** — branch name required; enters worktree follow-up.
4. **Stash current changes (`git stash`) then execute `/go`** — `git stash push -u -m "/go autostash <X>"`, stay on `<X>`; Step 6 pops it. When `<stash-orphan-count>` > 0 the label gains a `(WARN: <N> orphan autostash already on stack)` suffix.

**Worktree follow-up (Clean opt 3 / Dirty opt 3)** — ask: "Which branch should the worktree check out? Provide the branch name."
- Branch exists locally → `git worktree add ../<repo>-<branch> <branch>`; edits / PRE log / commit go under that path.
- Branch does not exist → ask "Branch `<branch>` does not exist. Provide the base branch (default = `<X>`)", then `git worktree add -b <branch> ../<repo>-<branch> <base>`.
- Target directory exists → stop and report.

**Switch-branch follow-up (Clean opt 2)** — same "branch name → ask base if absent" flow with `git checkout` / `git checkout -b <branch> <base>`. Clean path only (a dirty tree would come along).

**Extra-check question** (same call; only when the plan already points to an **extra check** — beyond the done-criteria: old-versus-new comparison, replay, mutation test, benchmark, full-suite re-run): what it runs, why, rough cost; options **Run it in Step 3** / **Skip it**, your recommendation first. Run → it joins the PRE "Validation criteria".

After the choice, print **two lines** in `conversation_language` (the prefixes stay English and lead the line):
- `Strategy: <chosen path>` — e.g. `stash then stay on develop (Step 6 auto pop)`.
- `Language axes: conversation_language=<value> · content_language=<value> (source: ai_context/skills_config.md §Language)` — values verbatim.

If `git checkout` / `git worktree add` / the WIP commit / `git stash` fails → stop and report.

## Step 1: PRE log registration (register before acting)

> **Protocol owner**: this step defines the PRE template — header fields, the `Status: PRE` token, the five section names below. `/post-check` reads them as its intent baseline; renaming any needs the lockstep edit in `ai_context/conventions.md §Cross-File Alignment` (row "PRE/POST/REVIEW change-log protocol").

> **Language**: the PRE log is a disk artifact → `content_language`, even though `## Background / Trigger` and `## Conclusion and decisions` paraphrase a discussion held in `conversation_language`. Translate the gist; do not carry the discussion's language over. The `LOG:` echo line is user-facing.

**No PRE log → no file changes.** Before touching any code / schema / prompt / docs / ai_context / skill file, create this round's log file and write the PRE section — the intent baseline for `/post-check` and the anchor you re-read in Step 5. If the write fails, stop and report; do not enter Step 2.

- Filename: `<## Activity sources.Change logs.Path>/<.Filename time pattern with slug substituted>` (defaults: `logs/change_logs/` + `{YYYY-MM-DD}_{HHMMSS}_{slug}.md`). Timestamp per the `## Timezone` command template, or its declared fallback when missing. slug = short semantic English name.
- Echo one line: `LOG: logs/change_logs/...md`.
- Notify: once the PRE section is written, emit `started` (`## Notifications`).

```markdown
# {slug}

- **Started**: {YYYY-MM-DD HH:MM:SS} {timezone abbrev per `## Timezone`}
- **Branch**: {work branch at /go entry}
- **Type**: GO
- **Status**: PRE

## Background / Trigger
{session context, user original ask, upstream discussion chain summary}

## Conclusion and decisions
{plan decided at /go entry: direction picked, what changes, what does not}

## Planned action list
- file: {path} → {change focus}
- ...

## Validation criteria
- [ ] {a check that decides whether this change is done}
- ...

## Execution deviations
(append during execution; write "none" if no deviation)
```

**Validation criteria are the done-criteria, not a wish list.** List the concrete, executable checks without which this change could not be called done (at least one; e.g. `import has no error` / `grep residue = 0` / `smoke X passes`) — and nothing else: Step 3 runs every item, so each extra one is cost. An extra check is listed only when the user approved it at Step 0; one that comes up later follows Step 3.

## Step 2: Implement code / schema / prompt / config

Change schema, prompt, code, config per the discussion.

- Consult the Cross-File Alignment table in `ai_context/conventions.md` (when present) to list linked files up front.
- A doc or sibling file you notice mid-implementation goes into the PRE log's **Execution deviations** and is handled in Step 4. Chasing it now is how a change drifts.

**Separate parts are written in parallel.** When the plan holds two or more parts that each bring their own modules and tests and touch different files, one sub-agent writes each part — usually two to four. A single part, parts that keep changing the same files, a small change, or a runtime without sub-agents → write it yourself, in order.

1. **First write what the parts share** (interfaces, types, schemas, common test fixtures) and note the split — part → files it owns — under the PRE log's Execution deviations.
2. **Each brief** names the part and its slice of the plan, the files it owns, the shared interfaces and the checks it has to pass. Terms: work in this working tree (a separate worktree would lack the uncommitted shared code); edit only your own files and report what has to change elsewhere; run tests and formatters on your own files only; no commit, branch switch or stash. The brief ends as in Step 5.
3. **Join the parts**: read every diff against the plan, make the changes they reported, run the tests that cross the parts. A sub-agent's "done" is a claim until you have checked it.

## Step 3: Verify

Notify: emit `phase` · `verify` on entry (`## Notifications`).

**Code reviewers start now, not in Step 5**, when that step calls for sub-agents: the code is written, so they read while you verify and write the docs. Decide by its "How to run it" who reads what. Code still due in a linked file or on the Step 2 deviations list is changed before they start, not in Step 4.

**Code under review stays as it is** until the last reviewer of its part is back, for you too. What you find in it meanwhile joins the list of that part (Step 5, Findings), a failed check with an easy fix included. The one exception is a fault that keeps the reviewers or the other checks from working at all, such as an import error: fix it at once and tell the reviewers of that part which lines changed.

Run the checks declared in the PRE "Validation criteria" — each one, none silently dropped or substituted. Then, by what the diff requires:

- **Nothing beyond the PRE criteria** when the diff touches **no executable code AND no data-contract file** (pure docs / ai_context / prompt-text / comments) → print `Step 3: PRE criteria only — no executable / data-contract change this round`. The criterion is the diff's file types, not a sense that it looks safe.
- **Executable code changed** → import check + smoke the touched code paths.
- **Diff touches `## Data contract directories`** (skip when `(none)`) → run the project's contract validator once.

**An extra check that comes up mid-run** may run unasked if it answers a specific question this run raised (a failure, an anomaly, a result contradicting the plan, a concrete risk you spotted — not a routine "to be safe" re-check), stays targeted (affected cases or a sample, not the whole suite), touches nothing outside the working tree, and such checks stay small next to the change — minutes, not hours. Sub-agents you dispatch included. Log each under "Execution deviations" (what, why, result); a larger one is proposed in the Step 6 wrap-up.

A failure in code under review waits for the list of its part (Step 5); any other is fixed immediately. After the fix **re-run only the items that failed**, not the whole list. Every PRE criterion ends this step checked, marked blocked with its cause, or waiting for that fix; all carry into Step 6's "Validation results". Report pass / fail to the user in `conversation_language` (quoted tool output stays verbatim; `PASS:` / `FAIL:` stay English).

## Step 4: Docs & alignment (durable record of what was built)

Record what was **actually built** (docs follow implementation).

**Done-criterion — `ai_context/` is true and complete for this change before the commit.** It is the memory every later session starts from: a durable fact this change added is recorded there, and a statement it made false is corrected, in this round. A fresh session reading only `ai_context/` must not be misled about anything this change touched. Step 5 checks this.

What to update (by what this change actually touched):

- **`ai_context/requirements.md` / `architecture.md`** and their long-form sources `docs/requirements.md` / `docs/architecture/`: user-visible contract, acceptance criteria, boundaries → requirements; module / interface / state machine / call graph / entry point / workflow contract → architecture. Both layers hold the fact, so both get the change; put the detail in `docs/`, the summary in `ai_context/`.
- **`ai_context/decisions.md` + `docs/decisions.md`** — one pair, same `#N`, always changed together. Record only a decision that was genuinely contested and might be re-proposed. Per `ai_context/decisions.md §Format`: overturns an existing `#N` → supersede in place in both; kills an entry's whole topic (evidence in this round) → prune from both; else append index line + archive entry. Full-scan pruning is `/compress-ai-context`'s job.
- **`ai_context/handoff.md`** — `§Current State` cells, `§Next Steps` rows, `§What The User Cares About`, when this change moved any of them.
- **Linked files from the Cross-File Alignment table** and the Step 2 deviations list.
- **Prompt sources** (`## Activity sources.Prompt sources.Path`; skip `(none)`) on prompt behavior change; **`README.md`** only on directory / entry-point / startup change.
- **`docs/todo_list.md`** — entries this change completed move wholesale to `## Completed` in the archived TODO list (`## Activity sources.Archived TODO list.Path`): title + completion form + one-line summary + this round's log link; then refresh the `## Index` per the File guide. Only entries this change produced or completed; review findings are not registered here.

**Proportion**: edit an entry because its content changes, not because its pair was touched. An entry that is still accurate stays exactly as it is — no re-phrasing.

Authoring: follow the MAINTENANCE block atop each `ai_context/` file (compact entries; current design only — no "old / legacy / deprecated / formerly"); replace real content per `## Sensitive content placeholder rules` (skip when empty). A finding that needs re-discussion goes to Step 5's "suggest registering" list.

## Step 5: Review (once, sized by risk)

> **Language anchor reset**: Step 4 just wrote `content_language` text and sub-agent reports may come back in English. Before rendering anything to the user in this step, re-echo verbatim `conversation_language=<value>` · `content_language=<value>` from §Language. Findings and the suggest-list are user-facing → `conversation_language` (labels `file:` / `line:` / `suggest segment:` stay English). An in-place fix follows the edited file's `content_language`.

Notify: emit `phase` · `review` on entry (`## Notifications`).

**Re-read the PRE log first.** After Steps 2–4 you have drifted from the original intent; recalibrate, and confirm you did what was planned, no more.

**What one review covers**:

1. **Code** — the changed code plus its callers / callees / importers / shared state: wiring still coherent (names, params, return values, state machines, gates) and correct (boundaries, null, exception paths, concurrency, retry / rollback, swallowed errors; data-loss / security / performance regressions).
2. **Surface** — `ai_context/` / `docs/` / `## Data contract directories` / prompt sources / README / directory structure / committed examples (skip `(none)` sections): the Step 4 done-criterion holds; every linked file agrees with the change on names, flows, states and terminology; no residual old descriptions or `old / legacy / deprecated / formerly` wording; no `## Sensitive content placeholder rules` violation; renamed paths traced to every reference.

**How to run it — decide by the work, not by the file count**:

- **Risk.** A change touching a data contract, an irreversible operation, concurrency, security or cross-module state earns an independent reviewer even at two files. A fifteen-file mechanical rename does not; a residue grep settles it.
- **Independence.** A sub-agent starts fresh and is not anchored on how you just implemented the change — that is its value on a risky one; the agent that wrote a part never reviews it. Code and Surface share little context, so they parallelise cleanly.
- **Speed.** Sharding Code across several sub-agents pays off only when each shard outweighs the cost of spawning and briefing it.
- **Slowest part.** Everything waits for the last reviewer. So the part that will clearly take longest (a long script, many separate things to check) never goes to one reviewer alone: two or three read it at the same time, each with its own list of questions.
- **Timing.** Code reviewers have been running since Step 3; the Surface reviewer starts on entering this step, once the docs exist.
- Small and low-risk → one inline pass over both dimensions, no sub-agents.

Never, because each multiplies cost without adding certainty: **a refuter agent per finding** (verify a finding yourself by reading the lines it cites); **two reviewers with the same questions on the same files**; **a second review round after fixes** (re-check only the spots that were fixed, inline).

> **Every sub-agent brief ends with**: (a) the `LOG:` path and "read the PRE section first"; (b) "Reply in `conversation_language`=`<value>`; write any disk artifacts in `content_language`=`<value>`"; (c) the `ai_context/` files it needs — it does not read the whole folder; (d) for a reviewer: "you are read-only until you get a list to fix". Every sub-agent that writes, reviews or fixes runs at your own model and effort, Surface review included — leave both unset (naming another model also drops your effort level). Only mechanical work, such as a residue scan or fetching a page, takes a small model (`CLAUDE.md` / `AGENTS.md` §Delegation).

**Findings**:
- **One list per part, then one fix.** Once all reviewers of a part are back, confirm what they found, add what you found there yourself, and put findings with the same cause together. One agent fixes the whole list in one pass: continue a Code reviewer of that part (Claude: `SendMessage`; elsewhere a fresh sub-agent with the same brief) with the list and the files it may edit, on the terms of Step 2. Parts do not wait for each other; a cause that two parts share makes one list of both. You take the docs and what belongs to no part, then read every diff and run the tests that cross the parts. Only a few findings → fix them yourself.
- **Small and worth fixing** (typo, missed placeholder, dangling reference) → fix on the spot; in code still under review it joins the list.
- **Not worth fixing** → say so in one sentence in total; do not enumerate trivia.
- **Bigger / cross-scope / needs re-discussion / outside this round's intent** → do not write `docs/todo_list.md` yourself; list a "**suggest registering to todo_list**" block in chat (file + line, summary, suggested segment). The user decides; `/todo-add` or the next `/go` lands it.

## Step 6: Ship — POST log + commit + wrap-up

> **Protocol owner**: this step defines the POST template — the four section names below and the `Status: DONE | BLOCKED` transition from `PRE`. `/post-check` reads them and appends its `REVIEWED-*` state; same lockstep row as Step 1.
>
> **Language**: POST log + commit message → `content_language`. Then, before the wrap-up prose / `<ask tool>` prompt / final state line, re-echo verbatim `conversation_language=<value>` · `content_language=<value>` from §Language — this is the last user-facing output of the run and it follows a disk write. Wrap-up text → `conversation_language` (`stash` / `worktree` / `HEAD` stay English).

Notify (`## Notifications`): emit `phase` · `ship` on entry; then exactly one terminal event — `failed` right after 6a writes `Status: BLOCKED`, or `completed` after the 6b commit lands with `Status: DONE` (stash path: after 6c's pop succeeded).

**6a — POST log.** Append to **the same file Step 1 created**:

```markdown
<!-- POST phase fills in -->

## Landed changes
{one-line outcome summary; the file-level detail IS the commit diff — do not re-enumerate it here}

## Diff from plan
{vs PRE "Planned action list": what was added / removed / modified; "none" if nothing}

## Validation results
- [x] {PRE validation 1} — {output summary}
- [ ] {PRE validation 2} — {failure cause}
- ...

## Completed
- **Status**: DONE | BLOCKED
- **Finished**: {timestamp per `## Timezone`, same timezone as PRE Started}
```

**6b — Commit** on the branch Step 0 locked.
- `git status` shows only this change; scan per `## Do-not-commit paths` (fallback: `.gitignore` + `ai_context/conventions.md`).
- Message style per `git log --oneline -10`.
- **The change and its PRE/POST log file are one commit**; afterwards `git status` is clean.
- Worktree path: commit inside the worktree; cleanup is 6c's question.

**6c — Wrap-up**, by the Step 0 path. `/go` does not fan out to other branches and does not switch back to any "main branch".
- **Clean opt 1 / Clean opt 2 / Dirty opt 1 / Dirty opt 2** → nothing left; no question.
- **Dirty opt 4 (stash)** → on `<X>`, `git stash pop`. Failure (conflict / stash lost) → stop and report; success → print `stash popped and restored`; no question.
- **Clean opt 3 / Dirty opt 3 (worktree)** → **<ask tool>** once: "`/go` complete; this commit landed on `<branch>`. How to handle worktree `../<path>`?"
  1. **Keep worktree (recommended — convenient for continued work)** — leave it; print its path.
  2. **Clean up immediately (`git worktree remove`)** — run `git worktree remove ../<path>` from the source repo root. Fails on dirty files → stop and report; never add `--force`.

End with one state line: `/go` complete; current HEAD = `<branch>`; commit landed; worktree kept / cleaned if any; sync to other branches via `/forward`. A proposed extra check (Step 3) follows on its own line.
