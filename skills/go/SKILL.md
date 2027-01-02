---
name: go
description: >-
  Land multi-file changes with a PRE log, implementation, verification, aligned docs, review and local commit. Triggers: /go or a full plan-to-ship change. For explicit multi-model delivery use /go-team.
---

> **Language**: per `ai_context/skills_config.md §Language`.
>
> | Surface | Axis |
> |---|---|
> | disk-bound output — PRE/POST log, docs, ai_context, code / skill / config edits, commit message | `content_language` |
> | user-facing — chat prose, `<ask tool>` prompts + labels, progress entries, Strategy / findings / state lines | `conversation_language` |
> | code identifiers, file paths, field names, frontmatter keys, structural prefixes (`Step N:` / `LOG:` / `PRE` / `POST` / `Status:` / `REVIEWED-*`), quoted tool stdout/stderr | stay English |
>
> The axis values are re-stated at Steps 0, 1, 5 and 6 and at the end of every sub-agent brief.

# /go — heavyweight landing path

Land the agreed change. Use `$ARGUMENTS` as its focus.

Seven steps, one role each: **Step 0** work-location · **Step 1** PRE-log registration · **Step 2** implement · **Step 3** verify · **Step 4** docs-&-alignment maintenance · **Step 5** review · **Step 6** ship.

After compaction or uncertainty, re-read this skill and the PRE log before continuing.

## Progress

- With structured progress, register Steps 0–6 as `pending` before starting. On entry mark the current step `in_progress` and its predecessor `completed`. Close the last step at the end. No duplicate chat lines.
- Otherwise print one line on entry. Both formats use `Step N: <title>` with the title in `conversation_language`.
- A skipped step is never silent: print `Step N skipped (reason: …)`.

**<ask tool>**: Claude → `AskUserQuestion` (max 4 questions per call, batch beyond); other runtimes → list questions + options in the response and let the user answer in one pass.

## Notifications

Mails about this run, off unless the project has `.holo.local.json` (written by `/notify-setup`). **<notify>** = `${CLAUDE_PLUGIN_ROOT}/skills/notify-setup/scripts/holo_notify.py`; variable unset → `.agents/skills/notify-setup/scripts/holo_notify.py` in the project, else the same path under the installed plugin root. Script not found → skip every emit silently.

`python3 <notify> emit --type <type> --run-id <PRE log filename without .md> --phase <phase> --result '<one short sentence>'`, with `--task-id <T-ID>` when this run serves a todo entry, and `--agent` / `--model` / `--effort` with what you actually know about yourself — omit what you do not know, never guess. Free text in single quotes, without a `'`: in double quotes the shell runs backticks. `--result` is disk-bound → `content_language`; no log excerpt, code or secret. The script owns the contract: `python3 <notify> --help`, flags in `emit --help`.

| `--type` | When | `--phase` |
|---|---|---|
| `started` | the PRE log is on disk | `pre` |
| `phase` | entering Step 3 / 5 / 6 | `verify` / `review` / `ship` |
| `needs_human`, with `--action '<what the user must do>'` | after `started` and before the terminal event, when the run stops to wait for the user (a "stop and report", a decision that is not yours; not the questions of Step 0 and Step 6c) — emit before stopping | current phase |
| `completed` | the commit landed with `Status: DONE`; stash path: only after the pop succeeded (a failed pop is a `needs_human`) | `ship` |
| `failed` | `Status: BLOCKED` is written, or the run is abandoned after `started` | current phase |

Events are transitions of the run, each emitted once. **The end of a reply is not an event and is not completion.** The script never fails the run and prints one line: `notify: off` → skip the remaining emits, silently. `not sent (…)` → relay it once, skip the rest. `send failed (…)` → relay it in one line, keep emitting. `wrong call (…)` → correct it, emit again.

## Step 0: Setup — load config + lock work location

**0a — Load skills config.** Read `ai_context/skills_config.md` and apply the contract in its header: file or a required `##` header missing → stop and report what is missing; body `(none)` or empty → skip the related step; a listed path that does not exist → stop and report the drift.

This skill uses `## Background processes` (artifact / log entries are run-time outputs; one absent on disk means no output yet — not drift), `## Do-not-commit paths` (entries are match patterns; one absent on disk matches nothing — not drift), `## Timezone`, `## Sensitive content placeholder rules`, `## Data contract directories` and `## Activity sources`, each named where a step uses it.

**0b — Lock the work location.** Ask once here (location and any extra check), never during Steps 1–5. Batch any worktree and TODO questions at wrap-up. Never switch branches on your own.

Check `git branch --show-current` → `<X>` (empty → say that the commit will belong to no branch), `git status --porcelain`, the probe per `## Background processes` (`pgrep -f '[t]rain.py'`: first letter in brackets, or it finds its own shell), `git stash list | grep -F "/go autostash"`. A merge, rebase or cherry-pick under way (`git status` says so) → stop and report. Then **<ask tool>**, one call (prompts + labels in `conversation_language`): name `<X>` and what you found, and ask where to work. While an associated process runs, leave out **Another branch** and **Stash first**, which change files under it.

**Clean tree** → offer:
1. **In place** (recommended) — edits, PRE log and commit land on `<X>`.
2. **Another branch** — `git checkout --no-overwrite-ignore <branch>`, not a worktree; clean tree only (a dirty tree would come along).
3. **Separate worktree** — `git worktree add ../<repo>-<branch> <branch>`; edits, PRE log and commit go under that path. Target directory exists → stop and report.

**Dirty tree** → offer:
1. **Commit the WIP first** (recommended) — one WIP commit under `/commit`'s safety-net scan, default subject `wip: <X> snapshot before /go`, overridable by `$ARGUMENTS`; then in place.
2. **Run without handling it** — in place; the uncommitted changes go into this change's commit.
3. **Separate worktree** — as above.
4. **Stash first** — `git stash push -u -m "/go autostash <X>"`, then in place; the hash of the new entry (`git rev-parse 'stash@{0}'`) goes into the PRE log, Step 6 pops that one. An entry of that name already there is left from a crashed run or belongs to a `/go` still at work: warn in one line above the question (how many, since when) and with `(WARN: <N> autostash already on stack)` at this label, but ask nothing about it.

Another branch or worktree: ask for the branch name; it does not exist → ask for its base (default `<X>`) and create it with `-b`.

**Extra-check question** (same call; only when the plan already points to an **extra check** — beyond the done-criteria: old-versus-new comparison, replay, mutation test, benchmark): what it runs, why, rough cost; options **Run it in Step 3** / **Skip it**, your recommendation first. Run → it joins the PRE "Validation criteria". The project's **full tests** are no extra check: you decide on them yourself (Step 5), and ask here only when they cost money or reach a real account.

After the choice, print **two lines** in `conversation_language` (the prefixes stay English and lead the line):
- `Strategy: <chosen path>` — e.g. `stash then stay on develop (Step 6 auto pop)`.
- `Language axes: conversation_language=<value> · content_language=<value> (source: ai_context/skills_config.md §Language)` — values verbatim.

If `git checkout` / `git worktree add` / the WIP commit / `git stash` fails or saves nothing → stop and report.

## Step 1: PRE log registration (register before acting)

> **Protocol owner**: this step defines the PRE template — header fields, the `Status: PRE` token, the five section names below. `/post-check` reads them as its intent baseline: use them exactly as they stand.

> **Language**: the PRE log is a disk artifact → `content_language`, even though `## Background / Trigger` and `## Conclusion and decisions` paraphrase a discussion held in `conversation_language`. Translate the gist; do not carry the discussion's language over. The `LOG:` echo line is user-facing.

**No PRE log → no file changes.** Before touching any file, create this round's log file and write the PRE section. If the write fails, stop and report; do not enter Step 2.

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

**Validation criteria**: list only executable checks needed to call the change done (at least one). Step 3 runs each. Include full tests when needed (Step 5) and extra checks only if approved at Step 0.

## Step 2: Implement code / schema / prompt / config

- Consult the Cross-File Alignment table in `ai_context/conventions.md` (when present) to list linked files up front.
- A doc or sibling file you notice mid-implementation goes into the PRE log's **Execution deviations** and is handled in Step 4. Chasing it now is how a change drifts.

**Separate parts are written in parallel.** When the plan holds two or more parts that each bring their own modules and tests and touch different files, one sub-agent writes each part — usually two to four. A single part, parts that keep changing the same files, a small change, or a runtime without sub-agents → write it yourself, in order.

1. **First write what the parts share** (interfaces, types, schemas, common test fixtures) and note the split — part → files it owns — under the PRE log's Execution deviations.
2. **Each brief** names the part and its slice of the plan, the files it owns, the shared interfaces and the checks it has to pass. Terms: work in this working tree (a separate worktree would lack the uncommitted shared code); edit only your own files and report what has to change elsewhere; run tests and formatters on your own files only; no commit, branch switch or stash. The brief ends as in Step 5.
3. **Join the parts**: read every diff against the plan, make the changes they reported, run the tests that cross the parts. A sub-agent's "done" is a claim until you have checked it.

## Step 3: Verify

Notify: emit `phase` · `verify` on entry.

**Plain /go**: start Code reviewers here if Step 5 calls for them. Finish linked code and pending Step 2 code changes first. **/go-team**: defer reviewer dispatch until after Step 4.

**Code under review stays as it is** until the last reviewer of its part is back, for you too. What you find in it meanwhile joins the list of that part (Step 5, Findings), a failed check with an easy fix included. The one exception is a fault that keeps the reviewers or the other checks from working at all, such as an import error: fix it at once and tell the reviewers of that part which lines changed.

Run the checks declared in the PRE "Validation criteria" — each one, none silently dropped or substituted; only the full tests wait for Step 5. Then, by what the diff requires:

- **Nothing beyond the PRE criteria** when the diff touches **no executable code AND no data-contract file** (pure docs / ai_context / prompt-text / comments) → print `Step 3: PRE criteria only — no executable / data-contract change this round`. The criterion is the diff's file types, not a sense that it looks safe.
- **Executable code changed** → import check + the tests of the touched code (none → smoke it).
- **Diff touches `## Data contract directories`** (skip when `(none)`) → run the project's contract validator once.

**An extra check that comes up mid-run** may run unasked if it answers a specific question this run raised (a failure, an anomaly, a result contradicting the plan, a concrete risk you spotted — not a routine "to be safe" re-check), stays targeted (affected cases or a sample, not the whole suite), touches nothing outside the working tree, and takes minutes, not hours; the same for sub-agents you dispatch. Log each under "Execution deviations" (what, why, result); a larger one is proposed in the Step 6 wrap-up.

A failure in code under review waits for the list of its part (Step 5); any other is fixed immediately. After the fix **re-run only what failed and what the fix could affect**, not the whole list. Every PRE criterion ends this step checked, marked blocked with its cause, or waiting for that fix or the full tests; all carry into Step 6's "Validation results". Report pass / fail to the user in `conversation_language` (quoted tool output stays verbatim; `PASS:` / `FAIL:` stay English).

## Step 4: Docs & alignment (durable record of what was built)

Record what was **actually built** (docs follow implementation).

**Done-criterion**: before commit, a fresh session reading only `ai_context/` must find every durable fact this change added or altered. Correct stale statements this round. Step 5 checks this.

What to update (by what this change actually touched):

- **`ai_context/requirements.md` / `architecture.md`** and their long-form sources `docs/requirements.md` / `docs/architecture/`: user-visible contract, acceptance criteria, boundaries → requirements; module / interface / state machine / call graph / entry point / workflow contract → architecture. Both layers hold the fact, so both get the change; put the detail in `docs/`, the summary in `ai_context/`.
- **`ai_context/decisions.md` + `docs/decisions.md`** — one pair, same `#N`, always changed together. Record only a decision that was genuinely contested and might be re-proposed. Per `ai_context/decisions.md §Format`: overturns an existing `#N` → supersede in place in both; kills an entry's whole topic (evidence in this round) → prune from both; else append index line + archive entry. Full-scan pruning is `/compress-ai-context`'s job.
- **`ai_context/handoff.md`** — `§Current State` cells, `§Next Steps` rows, `§What The User Cares About`, when this change moved any of them.
- **Linked files from the Cross-File Alignment table** and the Step 2 deviations list.
- **Prompt sources** (`## Activity sources.Prompt sources.Path`; skip `(none)`) on prompt behavior change; **`README.md`** only on directory / entry-point / startup change.
- **`docs/todo_list.md`** — move completed entries to `## Completed` in the archive (`## Activity sources.Archived TODO list.Path`) with title, completion form, one-line summary and log link. Refresh `## Index` per the File guide. Leave unrelated entries alone. Never register review findings during this run.

**Proportion**: leave accurate entries untouched, even when their pair changed.

Follow each MAINTENANCE block. Describe current design only. Apply `## Sensitive content placeholder rules` when configured.

## Step 5: Review (once, sized by risk)

> **Language anchor reset**: before user-facing output re-echo `conversation_language=<value>` · `content_language=<value>` from §Language. Report in `conversation_language`. Fix files in `content_language`.

Notify: emit `phase` · `review` on entry.

**Re-read PRE first.** Check user intent, planned scope and deviations.

**What one review covers**:

1. **Code** — the changed code plus its callers / callees / importers / shared state: wiring still coherent (names, params, return values, state machines, gates) and correct (boundaries, null, exception paths, concurrency, retry / rollback, swallowed errors; data-loss / security / performance regressions).
2. **Surface** — `ai_context/` / `docs/` / `## Data contract directories` / prompt sources / README / directory structure / committed examples (skip `(none)` sections): the Step 4 done-criterion holds; every linked file agrees with the change on names, flows, states and terminology; no residual old descriptions or `old / legacy / deprecated / formerly` wording; no `## Sensitive content placeholder rules` violation; renamed paths traced to every reference.

**How to run it** (for /go-team use its schedule instead, including at Step 3):

- Risk and independence: use a fresh reviewer for data contracts, irreversible operations, concurrency, security or cross-module state, regardless of file count. Never have authors review their own part.
- Review Code from Step 3 and Surface once docs exist. Split the slowest substantial part among two or three reviewers by question. Split other work only when parallelism beats briefing cost.
- Small and low-risk → one inline pass. A mechanical rename may need only a residue search.
- No duplicate assignments. Only /go-team gives independent clients the same review brief.

**Ask reviewers** for concrete triggers, locations and consequences. Check whether this change adds unnecessary complexity. Pass the Findings criteria along. A clean review is valid.

Verify findings directly. No refuter per finding or second review round. Recheck fixed spots inline.

> **End native sub-agent briefs** with the `LOG:` path and "read PRE first" once registered, needed `ai_context/` files only, test process allowance (all agents together ≤ half the CPU cores), and "Reply in `conversation_language`=`<value>`, write files in `content_language`=`<value>`". Reviewers stay read-only until assigned fixes and run only their part's tests, never the full suite. Writers, reviewers (including Surface) and fixers inherit your model and effort (leave both unset). Only mechanical work may go lower per §Delegation.

**Findings** — verify claims at the cited lines. Merge common causes across parts. Judge by evidence, even for a lone report. What happens if nothing changes? Weigh the benefit against complexity, regression risk and verification cost.
- Fix defects, regressions and unmet requirements of this change. If unresolved, mark `BLOCKED` and explain. Never defer them to a TODO.
- Include worthwhile local improvements if low-risk, within scope and easy to verify. Silently drop personal preferences, speculative needs and changes without a clear payoff.
- Set aside only verified, high-impact separate work that cannot reasonably be done now, can safely wait and has no match in the configured TODO list (check before asking). Scope or size alone never qualifies. Report urgent risks and material gaps directly.
- After a part's last review, combine accepted fixes with your own. One owner per list, one pass, independent parts in parallel under Step 2. Continue an eligible native Code reviewer or brief a fresh fixer with the list and allowed files. Handle docs, unassigned or few fixes yourself. Read each diff and run affected and cross-part checks.

**Full tests** — run by you, never by a sub-agent; after the last fix, before Step 6; **once**:
- **Decide by the final diff, without asking.** Shared code, data formats, dependencies, configuration or several modules changed → run them. Docs or an isolated change → the related tests from Step 3 are enough. They cost money or reach a real account → only with the user's yes from Step 0; without it the item stays open and the wrap-up proposes them.
- **Command** and number of processes as the project's docs give them. Before the start note the command and the output file under "Execution deviations": a file outside the repository that names every test as it finishes (a report written at the end is lost when the run breaks off).
- **Slow and serial** — the docs give only a serial command and the pass took more than about 15 minutes → this round keeps to that command; the wrap-up proposes a parallel one: the command, how long the pass took, the docs file it belongs in once the user agrees. Half the CPU cores to start with; try it on a few tests first, without installing anything (not possible → say that it is untried). Tests that share one database or port stay serial. An unattended run over several todos (`/flow`) proposes nothing: its list settled the command.
- **A failure this change caused** → fix it, then run only what failed, every test the fix could affect, also through other modules and also one that passed, and what had not started, such as a linter after `&&`. Caused by the environment (port, memory, disk) → only the tests it hit, once that works again; not within a few minutes → they stay open. Any other failure → a finding outside this round: list it, do not fix it. A retry the command makes by itself is one: record it, no blind repeat on top.
- **An interruption** → the passes in the file still hold. Run what failed, what has no confirmed result (in flight included) and what never started, by test ID or in the smallest groups that cover it. A percentage or a last-failed list does not show what is unfinished.
- **The whole suite again** only when a fix changes shared behavior so broadly that the earlier results no longer hold. Note the reason.
- **Still failing** → the item stays open; when this change broke it, the round is `BLOCKED`.

## Step 6: Ship — POST log + commit + wrap-up

> **Protocol owner**: this step defines the POST template — the four section names below and the `Status: DONE | BLOCKED` transition from `PRE`. `/post-check` reads them and appends its `REVIEWED-*` state.
>
> **Language**: POST log + commit message → `content_language`. Then, before the wrap-up prose / `<ask tool>` prompt / final state line, re-echo verbatim `conversation_language=<value>` · `content_language=<value>` from §Language — this is the last user-facing output of the run and it follows a disk write. Wrap-up text → `conversation_language` (`stash` / `worktree` / `HEAD` stay English).

Notify (`## Notifications`): emit `phase` · `ship` on entry; then exactly one terminal event — `failed` right after 6a writes `Status: BLOCKED`, or `completed` after the 6b commit lands with `Status: DONE` (stash path: after 6c's pop succeeded).

**6a — POST log.** Append to **the same file Step 1 created**:

```markdown
<!-- POST phase fills in -->

## Landed changes
{one-line outcome summary; the commit diff holds the file-level detail}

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

Full tests in "Validation results": what ran, what was kept or run again and why, what was skipped or has no result; not needed → one line why. A gap leaves the item unchecked: a retry that passed does not show that the suite did.

**6b — Commit** on the branch Step 0 locked.
- Stage this change by name and look before you commit, in a call of its own: `git add <files> && git diff --cached --name-only`, scanned per `## Do-not-commit paths` (fallback: `.gitignore` + `ai_context/conventions.md`). Only this change → `git commit`. Also a file someone else staged → `git commit … -- <files>`, deleted files and old names included, keeps it out. What others changed or staged stays as it is; name it in the wrap-up.
- Message style per `git log --oneline -10`.
- **The change and its PRE/POST log file are one commit**; afterwards `git status` shows nothing of this run. Git ignores the log → commit without it, say so.
- Worktree path: commit inside the worktree; cleanup is 6c's question.

**6c — Wrap-up** on the chosen branch. No cross-branch sync or automatic switch back.
- **Stash first** → find the PRE hash in `git stash list --format='%H %gd'`, then `git stash pop 'stash@{<n>}'` on `<X>`. Conflict or missing entry → stop and report. Success → print `stash popped and restored`.
- **Only for qualifying deferred work** → give impact, reason to wait and recommendation. Ask which to register on the delivery branch, together with any worktree choice in one **<ask tool>** call. Only on explicit approval use `/todo-add` separately for selected items. Omit empty TODO sections, rejected ideas, counts and transcripts.
- **Separate worktree** → offer keep (recommended, print path) or remove. After any approved registration, keep a dirty tree and explain why. Only remove a clean tree on request with `git worktree remove ../<path>` from the source root. Report failure, never force.

Summarize material fixes and validation. End with a state line naming the skill, DONE or BLOCKED, branch / HEAD, commit and worktree outcome. Name /forward for branch sync. Put any proposed extra check or parallel test command on its own line.
