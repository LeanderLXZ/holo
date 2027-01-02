---
name: post-check
description: Re-validate the last /go against its PRE log + scan beyond the plan for cross-file conflicts. Read-only except a summary writeback. Triggers: re-confirm this change / after-check / review after /go completes / post-check.
---

> **Language**: per `ai_context/skills_config.md §Language`.
>
> | Surface | Axis |
> |---|---|
> | disk-bound output — the log writeback, its commit message | `content_language` |
> | user-facing — chat prose, `<ask tool>` prompt + labels, progress entries, scope / baseline lines, the full report | `conversation_language` |
> | code identifiers, file paths, field names, frontmatter keys, structural prefixes (`Step N:` / `H1` / `OQ1` / `Status:` / `REVIEWED-*`), report headings and table column labels, quoted tool stdout/stderr | stay English |
>
> The axis values are re-stated where output is produced: **Step 1** (anchor line), **Step 5** (writeback), **Step 6** (report render), and the end of every sub-agent brief.

# /post-check — the outside view after /go

`/go` reviews its own change before it ships; `/post-check` does not repeat that. On **one** `/go` round it takes the view `/go` cannot take of itself:

1. **Three-way reconciliation** — what the PRE section planned, what the POST section claims, what the commit actually contains.
2. **Validation spot-check** — re-run the claims that are high-risk or cheap, not all of them.
3. **Spread beyond the planned file list** — callers and consumers the plan never named, and commits that landed afterwards.
4. **Fresh-session test** — would a session that reads only `ai_context/` be misled about this change?

Items 1–2 are **track 1** (original requirement fulfillment); items 3–4 are **track 2** (impact spread). A whole-repo audit is `/full-review`.

`$ARGUMENTS`, if present, is an exact slug match for this round's log file; otherwise the most recent change log by filename timestamp is the intent baseline.

**Boundaries.** Read-only, with one exception: a summary appended to the log file and committed alone, without a push (Step 5). No edit to code / schema / prompt / docs / `ai_context/`, no fix, no entering `/go` — findings go to the user, and `/fix` is offered at the end.

**Output order.** Steps 2–4 collect and print nothing. Step 5 writes back and commits; Step 6 prints the full report as the last text of the run; only the Step 7 ask follows. The user decides from that report, so nothing may push it up.

## Progress

Track the steps so the run cannot lose its place:

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 0 / 1 / 1.5 / 2 ~ 7 before starting (`Step N: <title>`, all `pending`); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`.

**<ask tool>**: Claude → `AskUserQuestion`; other runtimes → list the question + options in the response and let the user answer.

**<skill tool>**: Claude → `Skill` (target `fix`, args = this round's log slug); other runtimes → print "User: please run `/fix <slug>` next" and stop.

## Step 0: Load skills config

Read `ai_context/skills_config.md` and apply the contract in its header: file or a required `##` header missing → stop and report what is missing; body `(none)` or empty → skip the related step; a listed path that does not exist → stop and report the drift.

This skill uses: `## Activity sources` (change-log path; TODO list, archived TODO list and prompt-source paths), `## Data contract directories` (Step 2 spot-check, Step 3 consumers), `## Example artifact directories` (Step 3 consumers), `## Sensitive content placeholder rules` (Step 4).

## Step 1: Scope this change

- **Log file**: `$ARGUMENTS` slug → exact match `*_{slug}.md` under `## Activity sources.Change logs.Path` (default `logs/change_logs/`); otherwise the most recent file there by filename timestamp.
- **Commit range**: `/go` commits the change and its log file together, so the commit that added the log file is the anchor. Confirm with `git log --oneline -n 10` + `git status`, and widen to neighbouring commits (typically the latest 1–N) when the plan evidently spans them. No log → take the range from recent history. Changes still uncommitted → use the working-tree snapshot.
- `git diff <base>..<go-head> --stat` (or `git diff --stat`) → the files this round touched. `git log <go-head>..HEAD --oneline` → commits that landed afterwards, for Step 3 (a `/post-check` writeback commit is not one of them).

Print two lines in `conversation_language` (commit SHAs, paths and axis values verbatim):

- `Review scope this round: commits {X..Y} (or working tree), N files`
- `Language axes: conversation_language=<value> · content_language=<value> (source: ai_context/skills_config.md §Language)` — plants the axes before the audit piles up context.

## Step 1.5: Load the intent baseline

**Type gate** — read the `- **Type**:` line in the log header:

- `Type: DO` → a `/do` log has no PRE phase, so there is nothing to reconcile. Print that log `<path>` is `Type: DO`, that `/post-check` targets `Type: GO` only, and that a `/do` change is reviewed by reading its diff or by running the next round through `/go` — then **stop the skill**.
- `Type: GO` → continue.
- `Type` missing → treat as `GO` and continue (logs written before the field existed are not backfilled, per `ai_context/conventions.md §Logging`).

Read both halves of the log:

- **PRE — the plan**: `## Background / Trigger`, `## Conclusion and decisions`, `## Planned action list`, `## Validation criteria`, `## Execution deviations`.
- **POST — the claims**: `## Landed changes`, `## Diff from plan`, `## Validation results`, and the `Status` (`DONE` / `BLOCKED`) under `## Completed`.

Print "intent baseline: `<log path>`" + a short structured summary of plan and claims.

- No log, or no PRE section → print "⚠️ intent baseline missing; skipping track 1, running only track 2" and continue with Steps 3–4.
- PRE present but POST absent (the round never reached its ship step) → reconcile plan against diff only, and say so in Track 1.

## How to run Steps 2–4 — decide by the work, not by the file count

Step 2 is yours: it needs one head holding all three accounts. For Steps 3–4 sub-agents are a normal tool; choose them by:

- **Risk.** A change touching a data contract, an irreversible operation, concurrency, security or cross-module state earns an independent reviewer for its consumers even at two files. A fifteen-file mechanical rename does not; a residue grep settles it.
- **Independence.** Step 3 (code and consumers) and Step 4 (`ai_context/` and docs) share little context, so they parallelise cleanly; a sub-agent that never saw the change being made is well placed for Step 4.
- **Speed.** Sharding Step 3 pays off only when each shard outweighs the cost of spawning and briefing it.
- Small and low-risk → one inline pass, no sub-agents.

Never, because each multiplies cost without adding certainty: **a refuter agent per finding** (verify it yourself by reading the lines it cites — every High / Medium a sub-agent returns, before it enters the report); **two reviewers with the same questions on the same files**; **a second audit round** (after fixes land, another `/post-check` is the user's call).

> **Every sub-agent brief ends with**: (a) the log path and "read its PRE and POST sections first"; (b) "Reply in `conversation_language`=`<value>`; you are read-only — if you do write a disk artifact, use `content_language`=`<value>`"; (c) the `ai_context/` files it needs — it does not read the whole folder. Every sub-agent that checks code, `ai_context/` or docs runs at your own model and effort — leave both unset (naming another model also drops your effort level). Only mechanical work, such as a residue scan, takes a small model (`CLAUDE.md` / `AGENTS.md` §Delegation).

## Step 2: Track 1 — three-way reconciliation + validation spot-check

Three accounts side by side: the **plan** (PRE), the **claims** (POST, `## Execution deviations`, the commit message), the **commit** (the actual diff). Evidence for "landed" comes from the diff, never from the POST text.

- Each **Planned action list** item → landed / partial / not landed in the diff. Not landed and not declared in `## Diff from plan` or `## Execution deviations` is a gap.
- Each decision in **Conclusion and decisions**, including what was said *not* to change → still true of the diff?
- Each **POST claim** → supported by the diff? Typical breaks: `## Diff from plan` says "none" while the diff contains undeclared files or lacks planned ones; `Status: DONE` beside an unchecked or blocked validation; a commit message that covers more, or less, than `git diff --stat` shows.
- **Linked files**: the Cross-File Alignment table in `ai_context/conventions.md` (when present) names the files that change together with the ones touched; one that needed the change and did not get it is a Missed Update. No table → Missed Updates are only the planned-but-unchanged items.
- **Todo**: when this change completed an entry of the TODO list (`## Activity sources.TODO list.Path`), the entry has moved wholesale to `## Completed` in the archived list (`## Activity sources.Archived TODO list.Path`) and the `## Index` is refreshed. A missed move is a Missed Update.

**Spot-check `## Validation results`** — claims too, but re-running them all repeats `/go`'s verify step. Re-run a claim only when it is:

- **high-risk** — it is the sole evidence for a data-contract change (`## Data contract directories`; skip `(none)`), an irreversible operation, concurrency, security or cross-module state; or
- **cheap** — a grep, an import check, a lint, one command that finishes in seconds.

Run only checks that leave the working tree unchanged. The rest is recorded as "claimed, not re-run". A result without an output summary, or one that substitutes a different check for the PRE criterion, is itself a finding.

## Step 3: Track 2 — spread beyond the planned file list

`/go` reviewed the files it planned and their immediate neighbours. Start from the diff's files and the linked files from the Cross-File Alignment table (consult it here when Step 2 was skipped), and look at what the plan did not name:

- **Callers and consumers** of everything the diff changed — symbol, signature, field, state, return value, gate, file path, config key, section name, output format: importers and callers in code; `## Data contract directories`; `## Example artifact directories`; the prompt-sources path (`## Activity sources.Prompt sources.Path`); README and directory descriptions (skip `(none)` sections). Does each still hook up and still agree with the change, or does "docs say A, code does B, samples say C" now hold somewhere?
- **Renamed or removed things** — grep the repo both ways: text still describing the old name / field / flow, and references left dangling to something this diff deleted.
- **Commits after the `/go`** (from Step 1) — does any touch the same files or their consumers in a way that conflicts with, reverts or duplicates this change?

The planned files are not re-reviewed line by line; a concrete bug you come across there is still reported.

## Step 4: Track 2 — the fresh-session test

`ai_context/` is what the next session starts from. Read the parts this change bears on as that session would, without the diff in mind — would it be misled?

- A durable fact this change added is recorded; a statement it made false is corrected; `handoff.md` (Current State / Next Steps / What The User Cares About) reflects it.
- A decision this round recorded sits in both the `ai_context/decisions.md` index and the `docs/decisions.md` archive under the same `#N`; one side missing is drift. Every `decisions.md #N`, relative path and anchor cited by this round's log or touched docs resolves.
- The text touched this round describes the current design only (no `old / legacy / deprecated / formerly` narration) and does not break `## Sensitive content placeholder rules` (skip when empty).
- The long-form `docs/` text for the same fact does not contradict the `ai_context/` summary.

Each miss — and each statement about the new behavior that reads two ways — is a finding: where, and how it would mislead.

## Step 5: Write back log (summary) + commit

> **Language**: the writeback and its commit message are disk artifacts → `content_language`.

Append this summary to the **intent baseline log file** — counts only; the findings text goes to the conversation in Step 6. A re-run appends a new block below the earlier writeback; the latest block is the current one.

```markdown
<!-- /post-check writes -->

## Review conclusion (full report in conversation)

### Track 1 — requirement fulfillment
- Fulfillment rate: {M/N plan items + K/L validations}
- Missed updates: {X} items (see conversation)

### Track 2 — impact spread
- Findings: High={h} / Medium={m} / Low={l}
- Open Questions: {q} items (see conversation)

## Review state
- **Reviewed**: {timestamp}
- **Status**: REVIEWED-PASS | REVIEWED-PARTIAL | REVIEWED-FAIL
  - PASS = track 1 fully landed AND track 2 has no High/Medium
  - PARTIAL = track 1 has gaps OR track 2 has Medium, no High
  - FAIL = track 1 largely unlanded OR track 2 has High
- **Conversation ref**: /post-check output in this session
```

Write the one `Status` token the three rule lines select (the rule lines themselves are not written). A POST claim that the diff or a re-run contradicts is a track 1 gap. `{timestamp}` uses the format and timezone of the log's `Started` line. For validations, K counts the ones that hold (re-run or claimed with evidence) out of L.

Then **commit this log file**, or it would surface in the next `/go`'s work-location question:

- the change itself is uncommitted (both belong in one commit), git ignores the log, no branch is checked out, or a merge or cherry-pick is under way → leave it uncommitted and say so;
- on the current branch, this file only: first `git add <log> && git diff --cached --name-only`, in a call of its own. Nothing else listed → `git commit -m '<message>'`; also a file another session staged → `git commit -m '<message>' -- <log>` keeps it out;
- message: `log({slug}): /post-check review writeback REVIEWED-PASS|PARTIAL|FAIL`;
- no push, no branch switch.

No log (baseline missing) → print "⚠️ no log to write back; review conclusion kept only in conversation", make no commit, and go to Step 6.

## Step 6: Print the full report in conversation

> **Language anchor reset**: Step 5 just wrote `content_language` text and sub-agent reports may have come back in English. Before rendering, re-echo verbatim `conversation_language=<value>` · `content_language=<value>` from §Language. The report prose (descriptions, evidence, reasons) → `conversation_language`; headings, table column labels and ID prefixes (`H1` / `M1` / `L1` / `OQ1`, `Missed Updates`) stay English.

The user decides from this report: print it in full — the Track 1 table, every numbered finding, Missed Update and Open Question; a count summary does not replace it. `/fix` recognises it by the `## Scope` → `## Track 1` → `## Track 2` heading sequence, so keep the headings as written:

```markdown
## Scope
- commits {X..Y} (or working tree), N files
- intent baseline: `logs/change_logs/{...}.md` (or "missing")

---

## Track 1 — original requirement fulfillment (reconcile)

| Plan item / claim | Status | Evidence |
|-------------------|--------|----------|
| {file A: change focus} | ✅ landed | {diff summary / line numbers} |
| {file B: change focus} | ⚠️ partial | {missing X} |
| {file C: change focus} | ❌ not landed | {file not touched; not declared in Diff from plan} |
| {POST claim} | ❌ contradicted | {what the diff shows instead} |
| {validation 1} | ✅ re-run pass | {command output summary} |
| {validation 2} | ❌ re-run fail | {error summary} |
| {validation 3} | ◻ claimed, not re-run | {POST output summary} |

**Missed Updates** (reconcile delta ∪ Cross-File Alignment delta):
- {file path — why it should have been synced but was not}

(No intent baseline → skip the table and print "no PRE log, cannot reconcile".)

---

## Track 2 — impact spread / unplanned side effects

### Findings

- **H1** `{file:line}` — {what is wrong, and for a fresh-session miss how it would mislead} — direct evidence / inference
- **M1** `{file:line}` — ...
- **L1** `{file:line}` — ...
- Other Low: {one sentence covering the Low observations not worth acting on}

---

## Alignment Summary
{do plan, claims, commit and `ai_context/` agree; which is least aligned; the fresh-session verdict in one sentence}

## Residual Risks
{not confirmed as bugs but worth caution — including high-risk validation claims that could not be re-run}

## Open Questions
- **OQ1** — {a point the repo cannot settle on its own; candidate directions}

## Recommendations

- **{H1 / M1 / L1}** → recommend {fix / todo / skip}: {one-sentence reason / approach}
- **OQ1** → recommend {candidate A/B}: {one-sentence reason}
```

Rules for the report:

- **IDs.** Every High and Medium is numbered individually with `file:line` (`H1`, `H2`, …; `M1`, …). Low findings worth acting on get `L1`, `L2`, … the same way; the rest are summarised in the one "Other Low" sentence, not enumerated. A track 1 gap or Missed Update that needs action also gets a finding ID so `/fix` can triage it: listed in the same `### Findings` list, tagged "(track 1)". It drives the verdict only through the track 1 conditions — the Status rule's "track 2 has High / Medium" and the writeback's High / Medium / Low counts cover track 2 findings only. The "Other Low" sentence is not a finding: not counted in `Low={l}`, and Findings still count as empty in Step 7. IDs are stable: later references use them, and a merged or withdrawn finding keeps its ID as a placeholder ("(merged into H1)" / "(withdrawn)") — nothing is renumbered.
- **Evidence.** Say whether each finding rests on direct evidence or on inference.
- **Recommendations** are for reference; the user decides. One entry per ID. A finding gets exactly one disposition word — `fix` / `todo` / `skip` — because `/fix` reads the word as written. An Open Question gets the candidate answer you lean to and no disposition word: it is the user's to decide, and `/fix` asks about it. Before choosing, ask: *Necessary?* (if leaving it only looks untidy → `skip` or `todo`) · *Can it be simpler?* (a three-line fix needs no helper, layer, config or flag) · *Out of scope?* (a "related fix" that spills past this round's goal → `todo`).

## Step 7: Handoff ask

**Gate**: before asking, confirm the conversation holds the full Step 6 report — Track 1 table, numbered Findings, Recommendations. The Step 5 count summary does not qualify; if the report is missing, print it first.

After the report, write no further summary and no next-steps prose, and make no further commit.

- **Nothing to triage** (track 1 fully landed AND Findings / Missed Updates / Open Questions all empty) → skip the ask; close with one short line such as "REVIEWED-PASS, nothing to hand off".
- **Otherwise** → **<ask tool>**: "Full report above. Run `/fix` now to triage this round's findings?"
  1. **Run `/fix` now (recommended)** — invoke **<skill tool>** targeting `/fix` with args = this round's log slug (omit args when the baseline is missing; `/fix` then picks up this session's report). `/fix` triages the findings into fix / todo / skip and delegates landings to `/go` or `/do`.
  2. **Not now** — stop; the user works from the report (`/fix` later, or `/go` directly when every item is decided).
