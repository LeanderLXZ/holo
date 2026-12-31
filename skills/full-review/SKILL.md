---
name: full-review
description: Whole-repo alignment audit — scan ai_context / docs / code / schema for drift, gaps, latent bugs; findings sorted by severity, archived. Triggers: full repo review / alignment audit / full-review / run a review pass.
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

**Boundaries.** Audit only. The one file this skill writes and commits is the review report (Step 3); nothing else is modified, nothing is pushed, no fix is attempted.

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

## Step 1: Read the project truth

Read `ai_context/` first — it is the handoff entry point and the claim the rest is measured against — then `docs/requirements.md` and `docs/architecture/`. Leave the change-log directory (`## Activity sources.Change logs.Path`) unread unless a conflict has surfaced and its history has to be traced.

## Step 2: Audit the whole repository

**Scope** — two dimensions, which together cover the repo:

1. **Code** — the directories in `## Source directories` (when `(none)` / empty: every subdirectory under the project root except `ai_context/`, `docs/`, `logs/`, `.git/`, `## Data contract directories` and prompts), including scripts.
2. **Surface** — `ai_context/`, `docs/`, `## Data contract directories`, the prompt-sources path (`## Activity sources.Prompt sources.Path`), `## Example artifact directories`, `README.md`, `.gitignore` (skip `(none)` sections).

**Checklist** — what to look for, in one place:

*Surface — do the layers that describe the project agree with each other and with the code?*

- `ai_context/` ↔ `docs/` ↔ implementation, and `docs/requirements.md` ↔ `docs/architecture/*`: conflicts, ambiguities, stale descriptions, promises the code does not keep, "doc says A, code does B, sample says C".
- **Decisions pair**: every `#N` in the `ai_context/decisions.md` index has a matching `#N` in the `docs/decisions.md` archive and vice versa, under the same section (skip when the project has no `docs/decisions.md`); no `decisions.md #N` citation anywhere in the repo points at a number absent from the index.
- **Data contracts** (schema / proto / OpenAPI / Pydantic / SQL DDL …) cover the core data structures the docs promise; no field-name drift between schema, code and docs.
- **Prompt templates** do not reference stale fields, old flows or removed files.
- **Committed samples** under `## Example artifact directories` match the spec, `ai_context/handoff.md §Current State`, README and docs.
- **`.gitignore` versus reality**: ignored paths that are tracked, local artifacts that are neither ignored nor meant to be committed.
- **Unsupported "done" claims**: anything stated as done / verified (handoff, README, docs) that the repo state does not back up.

*Code — does it hook up, and is what it does correct?*

- **Wiring**: names, fields, params, return values, gates still coherent across modules and with the docs.
- **Correctness**: edge cases, null / None, exception paths, concurrency, retry / rollback, error handling that hides bugs; data-loss, security and performance risks in new or long-unreviewed code; uncovered state-machine / gate / invariant branches; gaps in phase / recovery / commit-gate logic.
- **Core components**: each component named in `## Core component keywords` actually delivers the gating and validation the docs promise — look for "doc claims it will block, code does not block".
- **Hollow checks**: programmatic validations that are no-ops, empty or missing.
- **Leftovers**: legacy logic, half-migrated state, dead code.

**How to run it — decide by the work, not by the repo size**:

- **Risk.** Areas holding a data contract, an irreversible operation, concurrency, security or cross-module state earn an independent correctness reviewer. A directory of static templates does not; a consistency read settles it.
- **Independence.** Code and Surface share little context, so they parallelise cleanly, and a sub-agent starts without your assumptions about how the repo "should" work.
- **Speed.** Sharding Code by directory group pays off only when each shard outweighs the cost of spawning and briefing it.
- Small repo, or a narrow `$ARGUMENTS` focus → one inline pass over both dimensions, no sub-agents.

Whole-repo coverage holds in every case; only the split changes. Never, because each multiplies cost without adding certainty: **a refuter agent per finding** (verify a finding yourself by reading the lines it cites — do this for every High / Medium a sub-agent returns); **two reviewers with the same questions on the same files**; **a second audit round** to confirm the first (re-checking a stored report later is `/check-review`'s job).

> **Every sub-agent brief ends with**: (a) its dimension, its directory scope and the `$ARGUMENTS` focus; (b) "Reply in `conversation_language`=`<value>`; you are read-only — if you do write a disk artifact, use `content_language`=`<value>`"; (c) the `ai_context/` files it needs — a Code reviewer gets the ones describing its shard, not the whole folder (for the Surface reviewer the folder is the audit scope itself). Every reviewer runs at your own model and effort, Surface included — leave both unset (naming another model also drops your effort level). Only mechanical work, such as a residue scan, takes a small model (`CLAUDE.md` / `AGENTS.md` §Delegation).

**What a finding must carry**:

- The conclusion, why it is a problem, the scope of impact, and the evidence — file path and line number.
- "Inference" stated as such when it is not direct evidence.
- For a cross-doc conflict: which document should be treated as the truth. For stale `ai_context/`: how it will mislead a future session.
- Kind kept apart: bug / conflict / risk / architectural hazard — a "future optimisation" is not a bug.

Aim at problems that affect follow-up development or runtime correctness; do not pad the report with low-value opinions. When nothing is wrong, say "no clear problem found" and list the residual risks and the areas not covered.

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

   Before choosing a disposition, ask: *Necessary?* (if leaving it only looks untidy → `skip` or `todo`) · *Can it be simpler?* (a three-line change needs no helper, layer, config or flag) · *Outside this review's scope?* (a "related fix" that overflows the goal → `todo`).

## Step 3: Archive the report + commit

> **Language**: the report file and its commit message are disk artifacts → `content_language`, whatever language the audit notes and sub-agent reports arrived in. The `**Review model**:` label, the filename and the section headings stay English.

Write the complete report — the five sections above — to a new file:

`<## Activity sources.Review reports.Path>/<## Activity sources.Review reports.Filename pattern with {model} and {slug} substituted>` (defaults: `logs/review_reports/` + `{YYYY-MM-DD_HHMMSS}_{model}_{slug}.md`)

- **Timestamp**: run the `## Timezone` command template, or its declared fallback when missing.
- **`{model}`**: slug of the model that ran this review — lowercase, joined with `-`, no spaces, underscores or vendor prefix (`opus-4-7`, `sonnet-4-6`, `gpt-5`, `codex`; not `claude-opus-4-7`). `/check-review` filters on it.
- **`{slug}`**: short English name for this round's theme (e.g. `post-phase3_audit`).
- **File header** carries the line `**Review model**: <full model name> (`<model-id>`)`, matching `{model}` in the filename, so reviews by different models can be told apart.
- One review = one file: never append to or overwrite an earlier report. The directory holds review snapshots only — not change logs, not todo items.

Then **commit this file immediately** — left dirty, it would show up in the next `/go`'s work-location question for no benefit:

- on the current branch; `git add` only the report file, nothing else that happens to be dirty;
- message: `log(review_reports): /full-review {slug} ({model})`;
- no push, no branch switch.

## Step 4: Render the report in conversation

> **Language anchor reset**: Step 3 just wrote `content_language` text and sub-agent reports may have come back in English. Before rendering, re-echo verbatim `conversation_language=<value>` · `content_language=<value>` from §Language. Report prose (descriptions, evidence, reasons) → `conversation_language`; the five headings, ID prefixes and file paths stay English.

Print the same five sections in full, then one last line naming the archived file: `Report: <path>`. This is the last output of the run and the user decides from it (`/fix` and `/check-review` both pick the report up from this session or from disk). Do not start fixing.
