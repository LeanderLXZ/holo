---
name: fix
description: >-
  Triage findings from /post-check / /full-review / /full-review-team / /check-review into fix / todo / skip, then delegate fixes to /go or /do. Triggers: fix / fix it / triage findings / handle the review findings / /fix.
---

> **Language**: per `ai_context/skills_config.md §Language`.
>
> | Surface | Axis |
> |---|---|
> | disk-bound output — the fix brief (it becomes the discussion baseline of the delegated `/go` PRE log or `/do` run) | `content_language` |
> | user-facing — chat prose, `<ask tool>` prompts + labels, progress entries, the source / recommendation lines, the summary table, the wrap-up line | `conversation_language` |
> | code identifiers, file paths, field names, frontmatter keys, structural prefixes (`Step N:` / `H1` / `M1` / `L1` / `OQ1` / `REVIEWED-*`), quoted tool stdout/stderr | stay English |
>
> The axis values are re-stated where output is produced: **Step 0** (anchor line) and **Step 5** (wrap-up line, then fix brief).

# /fix — post-audit triage handoff

Triage the findings of the most recent review — `/post-check`, either full audit or `/check-review` — into three buckets (**fix / todo / skip**) and delegate the fix bucket to `/go` or `/do`. `$ARGUMENTS`, if present, selects the review (a slug or a model keyword).

The reviewer's recommended disposition is only a starting position; the user always picks. **Auto** accepts all recommendations as one bulk action; **Item-by-item** decides per finding. Open Questions (`OQ`) are triaged alongside `H` / `M` / `L` findings with their own wording (adopt / defer / skip).

**Boundaries.**

- `/fix` changes no code and writes nothing to disk: every landing is delegated to `/go` or `/do` through the fix brief.
- It never writes `docs/todo_list.md` itself: todo registration goes through `/todo-add`, which owns the entry format, the update-versus-create match and the Index refresh.
- It never runs `/post-check` after the fixes: re-verification is the user's call.
- Read the full source even when the conversation shows a summary. Do not reprint the report.
- No commit, no push.

## Progress

Track the steps so the run cannot lose its place:

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 0 ~ Step 5 before starting (`Step N: <title>`, all `pending`; Step 4 is one entry — 4a and 4b are alternative branches); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`.

**<ask tool>**: Claude → `AskUserQuestion` (max 4 questions per call, batch beyond); other runtimes → list questions + options in the response and let the user answer in one pass (still 4 per batch).

**<skill tool>**: Claude → `Skill` (target skill + args); other runtimes → print "User: please run `/go <slug>` next" (or `/do <slug>` / `/todo-add <segment>`) and let the user invoke it. Whatever the receiving skill needs is written into the conversation first, because it reads the conversation as its baseline.

## Step 0: Load skills config

Read `ai_context/skills_config.md` and apply the contract in its header: file or a required `##` header missing → stop and report what is missing; body `(none)` or empty → skip the related step; a listed path that does not exist → stop and report the drift.

This skill uses: `## Activity sources.Change logs.Path` + `Filename time pattern` and `## Activity sources.Review reports.Path` + `Filename pattern` (Step 1 source lookup).

Then print one line in `conversation_language`: `Language axes: conversation_language=<value> · content_language=<value> (source: ai_context/skills_config.md §Language)` — values verbatim; plants the axes in your own output before Steps 1–5 pile up context.

## Step 1: Locate findings source

Three tiers; the first that resolves wins.

1. **`$ARGUMENTS`** — a slug or a model keyword. Candidates:
   - a change log under `## Activity sources.Change logs.Path` whose filename contains the slug — it must carry a `## Review conclusion` writeback from `/post-check`, else it is not a candidate;
   - a review report under `## Activity sources.Review reports.Path` whose filename contains the slug. For a recognized model keyword or concrete model ID, use [the model filters](../check-review/SKILL.md) on the host `{model}` field alone. Ignore theme matches and change logs for those filters.
   - an in-session `/check-review` output whose `Source Report` path contains the slug.

   Several candidates → the most recent. None → stop and list the slugs / model entries that exist under the two paths.
2. **Most recent review in this session** — scan the conversation, newest first, for:
   - a `/post-check` report: the `## Scope` → `## Track 1` → `## Track 2` heading sequence (its Scope section names the log path);
   - a `/full-review` or `/full-review-team` result, including a compact summary ending with `Report: <path>`. Select that exact archive. A complete five-section report in the conversation without a path also qualifies.
   - a `/check-review` output: the `Source Report` → `Per-Finding Review` → `Proposed Execution Plan` sections.
3. **Disk** — the most recent change log that contains a `## Review conclusion` section, by its `**Reviewed**` time (its filename dates the start of the `/go`), and the most recent review report, by the time in its filename; take the newer one. File times do not count: after a clone they are all the same.

If the most recent review is an audit that failed to archive or gave
only a summary without a path, stop the session search and explain the
gap. Do not fall back to disk. For a selected audit, check that its path
is under the configured review directory and matches the filename pattern.
Read the whole file. Verify `## Findings` → `## Alignment Summary` → `## Residual Risks` →
`## Open Questions / Ambiguities` → `## Recommendations` in order. For a
complete inline report without a path use those sections directly. Ignore
quoted examples and paths in unrelated messages. If a selected reference
is invalid, unreadable or incomplete, explain and stop. Never silently
switch to another review or infer missing rows from a summary.

Nothing resolves → print "no recent `/post-check` / `/full-review` / `/full-review-team` / `/check-review` output found in this session or on disk; run one of those skills first, then `/fix`." and **stop**. Findings are never guessed from commit messages or other text.

A `/post-check` writeback in a change log holds counts only (several `## Review conclusion` blocks → the last one is current) — the findings themselves are in the report `/post-check` printed. When a change log is the source, read the findings from that report in this session; if the counts are non-zero and the report is not in the conversation, say so and stop (re-running `/post-check <slug>` regenerates it).

**Build the findings table** (in memory), one row per numbered finding, in source order — the unnumbered "other Low" summary sentence of a `/post-check` or `/full-review` report is not an entry:

- **ID** — the source's own (`H1`, `M2`, `L3`, `OQ1`, …), never renamed. Only when the source has no IDs, number in source order and say "IDs backfilled this round".
- **Severity** — `High` / `Medium` / `Low` / `OQ`.
- **File:line** — the finding's evidence anchor, or `(no file anchor)` when it is repo-wide.
- **Description** — one sentence trimmed from the source.
- **Recommendation** — read from the source's `Recommendations` entry for this ID, per the rule below. Keep what the entry literally offered; the asks quote it.

### Reading a recommendation

The review skills write one entry per ID: `recommend fix / todo / skip` for a finding; for an Open Question `recommend adopt <answer> / defer / skip` (`/full-review`, `/check-review`) or candidate answers without a disposition word (`/post-check`). Read each entry for what it says — reports archived before this wording was unified say "leave as todo" or "park todo", which is `todo`. Each row resolves to one of:

- **fix** (OQ: **adopt**) — the entry recommends exactly that.
- **todo** (OQ: **defer**) or **skip** — the entry recommends it; or the entry names several dispositions and `skip` or `todo` is among them ("fix or todo", "fix / skip"). The non-fix one wins — `skip` when present, otherwise `todo` — because a reviewer in two minds is not a mandate to change code.
- **needs your input** — no usable recommendation: no entry for this ID, no disposition word in it (every `/post-check` Open Question — candidates only, the user decides), or several offered with neither `skip` nor `todo` among them.

**After the table is built**:

- No findings at all (e.g. a `REVIEWED-PASS` log) → print `Selected findings source: <path>; no findings to triage. /fix exited.` and stop.
- Print `Selected findings source: <path or "in-session /post-check">; H={h} M={m} L={l} OQ={oq}; recommendations: <counts>`, where `<counts>` = `fix={f} todo={t} skip={s} (of todo + skip: {n} also named fix, {k} of them todo) needs-your-input={g}` — `{n}` are the rows a several-disposition entry resolved away from fix, which Auto will leave alone.
- Tier 1 selected a source while the session holds a more recent review → add `Note: $ARGUMENTS selected this source; in-session <type> at <path> would have been picked otherwise.`

## Step 2: Recommend `/go` vs `/do`

Apply `/do`'s envelope (owner: `/do` Step 1.1) to the rows recommended `fix` / `adopt`:

- **≥ 6 distinct files** implicated — the unique `File:line` anchors plus any other file a finding's description explicitly names → `/go`.
- **Any anchor under `docs/` or `ai_context/`** where that file is the target of the fix → `/go`.
- Otherwise → `/do`.

Print `Recommended: /go (or /do). Rationale: <one sentence — e.g. "fix subset touches 7 files across skills/ + docs/">`. Call the result `<RECOMMENDED>` and the other one `<OTHER>`.

## Step 3: Top-level mode dispatch (Auto / Item-by-item / Exit)

**<ask tool>**, one question, with all four options — rows that need input are handled inside Auto (4a.0), not by changing this ask. Only when nothing is recommended `fix` / `adopt` and nothing needs input, both Auto options are left out, since they would do nothing, and Item-by-item is the recommended one:

`{N} findings (<counts>); recommended landing path: /<RECOMMENDED>. Choose how to proceed.` When `g > 0`, add that Auto will ask about those `{g}` findings and stay Auto for the rest.

1. **Auto — apply the recommendations via `/<RECOMMENDED>` (recommended)** — only findings recommended `fix` / `adopt` are delegated; `todo` and `skip` recommendations are both left alone (Auto registers no todo). → Step 4a.
2. **Auto — apply the recommendations via `/<OTHER>`** — the same, delegating to `/<OTHER>` instead. → Step 4a.
3. **Item-by-item — decide each finding (and each OQ) myself** — every row is asked, whatever its recommendation. → Step 4b.
4. **Exit — drop the triage** — print `/fix exited; no actions taken` and stop: no delegation, no `/todo-add`.

## Per-finding ask (used by 4a.0 and 4b.1)

One question per row, exactly three options; up to 4 rows per `<ask tool>` call, `H` / `M` / `L` and `OQ` rows mixed freely in source order.

**H / M / L** — `<ID> (<file:line>): <description>. <what the reviewer said>. Choose disposition.`

1. **Fix** — include in this round's delegated landing
2. **Add todo** — register through `/todo-add` (a Next entry) instead of fixing now
3. **Skip** — neither fix nor register

**OQ** — `<OQ ID>: <question>. <what the reviewer said>. Choose disposition.`

1. **Adopt** — accept the suggested answer (when several were offered, the user says which) and fold it into this round's fix delegation
2. **Defer to todo** — register the question through `/todo-add` (a Discussing entry)
3. **Skip** — do not act on it this round

`<what the reviewer said>`: `AI recommends: <disposition>` (OQ: `AI suggests: "<answer>"`, also for a single candidate without a disposition word) for a single recommendation; `AI offered: <a> / <b>` when the entry named several; `AI recommendation: (none — pick yourself)` when there is none — never print a recommendation "unknown". **Option order**: what the reviewer recommended or offered comes first, the remaining options follow in fix → todo → skip (adopt → defer → skip) order.

## Step 4a: Auto path

**4a.0 — Ask about the rows that need input.** None → go to 4a.1. Otherwise put only those rows through the per-finding ask, and tell the user in the question that in Auto a "todo" / "defer" pick is not registered. Merge the picks back into the table; everything else stays Auto. One unclear finding is never a reason to fall back to Item-by-item for the whole round.

**4a.1 — Filter.** Keep the rows whose disposition is now `fix` / `adopt`; drop the rest without `/todo-add` — Auto means "accept the recommendations", and registering todos is an explicit choice made in Item-by-item.

- Nothing left → print one line: Auto found no finding recommended for fix, nothing delegated, how many were todo / skip, and — when any row resolved to `todo` / `defer` — their IDs with "re-run `/fix` Item-by-item to register them". Then stop.
- Otherwise → Step 5, which prints the wrap-up and hands the kept rows off to the target chosen in Step 3 (`<RECOMMENDED>` or `<OTHER>`).

## Step 4b: Item-by-item path

**4b.1 — Ask every row** through the per-finding ask, in source order, in batches of 4 until all are answered.

**4b.2 — Summary.** Print the table, then the bucket counts:

| ID | Severity | File:line | AI rec | User pick |
|---|---|---|---|---|
| H1 | High | path:line | fix | fix |
| H2 | High | path:line | fix | todo |

`Fix bucket: N findings. Todo bucket: M findings. Skip bucket: K findings.`

**4b.3 — Branch.**

- Fix and todo buckets both empty → Step 5 (all-skipped line) and stop.
- Fix bucket empty, todo bucket non-empty → 4b.5; nothing is delegated.
- Fix bucket non-empty → 4b.4.

**4b.4 — `/go` or `/do` for the user's fix bucket.** Re-apply the Step 2 rule to the bucket the user actually chose (it may differ from the reviewer's subset) → `<RECOMMENDED_2>` / `<OTHER_2>`. **<ask tool>**: `Fix bucket contains N findings. Recommended landing path: /<RECOMMENDED_2>. Choose how to land.`

1. **Auto — land via `/<RECOMMENDED_2>` (recommended)** — the fix bucket is handed off to `/<RECOMMENDED_2>` in Step 5 (same brief format, same args as the Auto path).
2. **Auto — land via `/<OTHER_2>`** — the same, delegating to `/<OTHER_2>`.
3. **Exit — drop the fix bucket (and the todo bucket, if any)** — print `/fix exited; no actions taken` and stop: no delegation, no `/todo-add`.

On option 1 / 2 → 4b.5 for the todo bucket (when non-empty), then Step 5, which hands the fix bucket off last.

**4b.5 — Todo bucket: one `/todo-add` per item.** `/todo-add` writes its entry directly and then asks whether to commit `docs/todo_list.md`. With more than one item, say so first in one line: `/todo-add` will run {N} times in a row, each with its own commit question.

`/todo-add` takes the item from the last turns of the conversation and does not guess, so before each invocation print the item as a fenced block:

```
Todo bucket item from /fix (source review: <path>):
- ID: <finding ID — H1 / M2 / OQ1 / etc.>
- File:line: <evidence anchor>
- Description: <one-line summary trimmed from source>
- Why registered as todo: <user's reason from 4b.1 pick, or "deferred per AI recommendation">
```

Then invoke **<skill tool>** with target `todo-add` and args `next` for an `H` / `M` / `L` finding, `discuss` for a deferred OQ (it carries an open decision). If a `/todo-add` run ends without writing (it may need the user to fill a gap or choose between matching entries, and the user may abandon it), continue with the next item.

A `/todo-add` commit the user declines leaves `docs/todo_list.md` modified; a delegated `/go` then finds a dirty tree and its Step 0 asks how to handle it.

Then → Step 5.

## Step 5: Wrap-up + hand-off

The hand-off comes last because the delegated skill's flow takes over the rest of the turn — anything queued after it (the todo bucket, this wrap-up) would be lost.

> **Language**: `/todo-add` may have just written to disk. The wrap-up line is user-facing → `conversation_language`: re-echo verbatim `conversation_language=<value>` · `content_language=<value>` from §Language before it. The fix brief that follows is the discussion baseline of the delegated round and ends up in its log → `content_language`. IDs, paths and skill names stay English.

**5a — Wrap-up line.** Print one line, `✓ /fix complete — …`, stating what applies: handing off to `/<target>` with N findings; M todo entries registered; all findings skipped, no action taken; always the source review path. When something is handed off, add that re-verification is not run automatically — `/post-check` after the delegated round is the user's call. On the Auto path, when any row resolved to `todo` / `defer`, add one more line naming those IDs: not registered; re-run `/fix` Item-by-item to register them.

**5b — Hand-off** (only when there are rows to land: the Auto rows kept in 4a.1, or the fix bucket after 4b.4 option 1 / 2). The brief is the contract with the receiving skill (`/go` cites it in its PRE "Background / Trigger"). Write it into the conversation as a fenced block, always with every part shown and with the reminder and proportion paragraphs verbatim:

```
Source review: <resolved source path> (Type: <GO|review_report|check-review-output>, status: <REVIEWED-PASS|REVIEWED-PARTIAL|REVIEWED-FAIL|n/a>)
Findings selected for fix: <comma-separated ID list, e.g. H1, H3, M2>
OQ resolutions (if any): <OQ1 resolved as "<answer>" | none>

Anti-over-engineering reminder: post-review fixes — minimal patches only. No opportunistic refactor / "while I'm here" cleanup / new abstractions / new tests / new flags. If a 3-line edit solves it, do not extract helpers. Reviewers picked these findings precisely because they are worth fixing on their own — do not bundle adjacent rewrites unless the reviewer flagged them.

Proportion: this round's verification only has to show that each selected finding is fixed, and its review looks only at the spots that were fixed — it does not re-validate or re-review the original change.

Per-finding detail:
- H1 (<file:line>): <description trimmed from source>
- M2 (<file:line>): <description>
- OQ1 (<file:line>): <description> — resolution: <answer>
```

Then invoke **<skill tool>** with the chosen target (Step 3 on the Auto path, 4b.4 on the Item-by-item path) and args `fix-from-<source-type>-<source-timestamp>` (e.g. `fix-from-postcheck-2026-05-23_094517`): source-type is `postcheck` / `fullreview` / `checkreview`; source-timestamp is the source file's filename timestamp, or the current time when there is no file. This is the last action of `/fix`.
