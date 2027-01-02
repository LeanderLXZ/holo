---
name: full-review
description: >-
  Whole-repo alignment audit — scan ai_context / docs / code / schema for drift, gaps, latent bugs; findings sorted by severity, archived. Use for /full-review or an ordinary whole-repo audit. Explicit cross-model audits use /full-review-team.
---

> **Language**: per `ai_context/skills_config.md §Language`.
>
> | Surface | Axis |
> |---|---|
> | disk-bound output — the review report file, the commit landing it | `content_language` |
> | user-facing — chat prose, progress entries, the anchor line, the report as rendered in the conversation | `conversation_language` |
> | code identifiers, file paths, field names, frontmatter keys, section headings and structural prefixes (`Step N:` / `Findings` / `H1` / `M1` / `L1` / `OQ1` / `**Review model**:`), quoted tool stdout/stderr | stay English |
>
> The axis values are re-stated where output is produced: **Step 0** (anchor line), **Step 3** (report file), **Step 4** (conversation render), and the end of every sub-agent brief.

# /full-review — whole-repo alignment audit

A "spec alignment + implementation risk" review of the entire repository: are docs, `ai_context/`, schema, prompts and implementation aligned, and where is the code wrong or fragile. `$ARGUMENTS`, if present, is this round's focus or extra concerns.

**Boundaries.** Audit only. The one file this skill writes and commits is the review report (Step 3); nothing else is modified, nothing is pushed, no fix is attempted. Use read-only investigation. No tests, jobs, TODO registration or subscription rounds in ordinary mode.

Five steps: **Step 0** config · **Step 1** read the project truth · **Step 2** audit · **Step 3** archive + commit · **Step 4** render in conversation. The archived report is the deliverable — after a context compaction, re-read this file before Step 3 so the file format and commit rules are in view.

## Progress

Track the steps so a long audit cannot lose its place:

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 0 ~ Step 4 before starting (`Step N: <title>`, all `pending`); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`.

## Step 0: Load skills config

Read `ai_context/skills_config.md` and apply the contract in its header: file or a required `##` header missing → stop and report what is missing; body `(none)` or empty → skip the related check; a listed path that does not exist → stop and report the drift.

This skill uses: `## Source directories` (Code scope), `## Data contract directories` and `## Example artifact directories` (Surface scope), `## Core component keywords` (checklist), `## Timezone` (report timestamp), `## Activity sources` (review-report path + filename pattern; prompt-source and change-log paths).

Then print one line in `conversation_language`: `Language axes: conversation_language=<value> · content_language=<value> (source: ai_context/skills_config.md §Language)` — values verbatim; plants the axes in your own output before the audit and any sub-agent reports pile up context.

State that the audit archives one report and whether it will commit
that file. An explicit invocation of either audit authorizes that local
commit unless the user declines. Honor any stricter instruction.

## Step 1: Read the project truth

Read `ai_context/` first — it is the handoff entry point and the claim the rest is measured against — then `docs/requirements.md` and `docs/architecture/`. Leave the change-log directory (`## Activity sources.Change logs.Path`) unread unless a conflict has surfaced and its history has to be traced.

## Step 2: Audit the whole repository

**Scope** — two dimensions, which together cover the repo:

1. **Code** — the directories in `## Source directories` (when `(none)` / empty: every subdirectory under the project root except `ai_context/`, `docs/`, `logs/`, `.git/`, `## Data contract directories` and prompts), including scripts.
2. **Surface** — `ai_context/`, `docs/`, `## Data contract directories`, the prompt-sources path (`## Activity sources.Prompt sources.Path`), `## Example artifact directories`, `README.md`, `.gitignore` (skip `(none)` sections).

Read and apply the [shared Code and Surface checklist](prompts/checklist.md) in full. Both audit modes use this checklist.

**Ordinary reviewer scheduling** (replaced by /full-review-team Step 2 for team audits):

- **Risk.** Areas holding a data contract, an irreversible operation, concurrency, security or cross-module state earn an independent correctness reviewer. A directory of static templates does not; a consistency read settles it.
- **Independence.** Code and Surface share little context, so they parallelise cleanly, and a sub-agent starts without your assumptions about how the repo "should" work.
- **Speed.** Sharding Code by directory group pays off only when each shard outweighs the cost of spawning and briefing it.
- Small repo, or a narrow `$ARGUMENTS` focus → one inline pass over both dimensions, no sub-agents.

Keep whole-repo coverage at every scale. Within a branch, give different
reviewers distinct work. Only team mode repeats the complete brief across
independent models. No refuter per finding or second audit round. Rechecking
a stored report later belongs to `/check-review`.

> **Native sub-agent briefs** end with the dimension, directory scope,
> focus, relevant `ai_context/` files and "Reply in
> `conversation_language`=`<value>`. Remain read-only. Disk language is
> `content_language`=`<value>`." Surface covers the whole context folder.
> Code reviewers read only what their assignment needs. Reviewers inherit
> their dispatcher's model and effort. Leave both unset. Only mechanical
> work may go lower per `CLAUDE.md` / `AGENTS.md` §Delegation.

**What a finding must carry**:

- The conclusion, why it is a problem, the scope of impact, and the evidence — file path and line number.
- "Inference" stated as such when it is not direct evidence.
- For a cross-doc conflict: which document should be treated as the truth. For stale `ai_context/`: how it will mislead a future session.
- Kind kept apart: bug / conflict / risk / architectural hazard — a "future optimisation" is not a bug.

**Decide what survives in both audit modes.** What happens if this stays unchanged?
Check the trigger, contrary evidence and actual impact, even for a lone
finding. Verify High and Medium claims at the cited lines. Merge symptoms
by root cause before assigning IDs. Keep distinct remedies separate.
Assess severity by consequence and likelihood. Discard preferences, speculative
extensions, cosmetic cleanup and abstractions without a practical benefit.
State serious uncertainty as a residual risk with the missing evidence.
No finding quota. A clean report says "no clear problem found" within
the verified scope and discloses any coverage gaps.

## Report format

> **Protocol owner**: this section defines the review-report body — the five sections and their order, the `H1` / `M1` / `L1` / `OQ1` ID scheme, the disposition words — and Step 3 defines the filename conventions and the `**Review model**:` header line. `/check-review` consumes them (file pick by pattern and `{model}`, body parse by section name, re-check under the same IDs) and so does `/fix` (it recognises the heading sequence and reads the disposition words). Changing any of them needs the lockstep edit in `ai_context/conventions.md §Cross-File Alignment` (row "Review-report protocol").

Findings lead; there is no opening summary. Five `##` sections, in this order:

1. `## Findings` — sorted High → Medium → Low. Every High and Medium is numbered individually (`H1`, `H2`, …; `M1`, …) with file path and line: `**H1** path/file.py:42 — …`. Low findings worth acting on are numbered the same way (`L1`, …); the rest are summarised in one closing sentence, not enumerated. IDs are stable: later references and `/check-review` use them, and a merged or withdrawn finding keeps its ID as a placeholder — nothing is renumbered.
2. `## Alignment Summary` — which layers are aligned and which are most misaligned, briefly; at its end, the false positives you ruled out, so the next reviewer does not chase them again.
3. `## Residual Risks` — worth watching though not confirmed as bugs.
4. `## Open Questions / Ambiguities` — points the repo cannot settle by itself and that need a product / architecture answer, numbered `OQ1`, `OQ2`, …
5. `## Recommendations` — for reference; the user decides. One flat list, one entry per finding ID and per OQ, each with exactly one disposition word because `/fix` reads the word as written:
   - `**H1** → recommend {fix / todo / skip}: {one-sentence reason / preferred approach}`
   - `**OQ1** → recommend {adopt <answer> / defer / skip}: {one-sentence reason}`
   - then the suggested landing order, by ID.

   Prefer the smallest effective correction (`fix`). Reserve `todo` for
   important, evidenced work impractical now but safe to defer and
   without an existing matching entry. Explain the impact and reason
   to wait. Use `skip` when action has no net benefit. Recommendations
   never register work. Resolve routine technical choices yourself.
   Keep only material questions the project cannot settle and give
   a preferred answer with its consequences when justified.

## Step 3: Archive the report + commit

> **Language**: the report file and its commit message are disk artifacts → `content_language`, whatever language the audit notes and sub-agent reports arrived in. The `**Review model**:` label, the filename and the section headings stay English.

Write the complete report — the five sections above — to a new file:

`<## Activity sources.Review reports.Path>/<## Activity sources.Review reports.Filename pattern with {model} and {slug} substituted>` (defaults: `logs/review_reports/` + `{YYYY-MM-DD_HHMMSS}_{model}_{slug}.md`)

- **Timestamp**: run the `## Timezone` command template, or its declared fallback when missing.
- **`{model}`**: slug of the model that ran this review — lowercase, joined with `-`, no spaces, underscores or vendor prefix (e.g. `opus-4-7`, `fable-5-2`, `gpt-5`, `codex`, `gemini-helium-xhigh`). `/check-review` filters on it.
- **`{slug}`**: short English name for this round's theme (e.g. `post-phase3_audit`).
- **File header** carries the line `**Review model**: <full model name> (`<model-id>`)`, matching `{model}` in the filename, so reviews by different models can be told apart.
- One review = one file: never append to or overwrite an earlier report. The directory holds review snapshots only — not change logs, not todo items.

Commit only this report when authorized. Before staging, leave the
report uncommitted and say why if the user declined, permission is
absent, Git ignores the file, HEAD is detached or a merge, rebase or
cherry-pick is underway.

- On the current branch stage only this file with `git add -- <report> && git diff --cached --name-only` in its own call. Inspect the list. Always use `git commit -m '<message>' -- <report>` so other staged work stays out.
- message: `log(review_reports): /full-review {slug} ({model})`;
- no push, no branch switch.

## Step 4: Render the report in conversation

> **Language anchor reset**: Step 3 just wrote `content_language` text and sub-agent reports may have come back in English. Before rendering, re-echo verbatim `conversation_language=<value>` · `content_language=<value>` from §Language. Report prose (descriptions, evidence, reasons) → `conversation_language`; the five headings, ID prefixes and file paths stay English.

Give a concise summary by default. State the verified scope, severity
counts and what matters most. Group related IDs with their impact and
suggested order. Include every High, material coverage gap, serious
residual risk and actual user decision with a recommendation when possible.
Leave the evidence and minor details in the archive. Omit empty groups.
A clean audit can be one sentence. Give all five sections in full on request.

End with exactly `Report: <path>` on its own line using the actual archived
file path. If the file could not be written, report that failure instead.
Never invent a path or start fixing.
