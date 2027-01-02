---
name: check-review
description: >-
  Re-check the latest review report — verify each finding is still present + attach file:line evidence. Read-only; user confirms then /go. Triggers: re-check review / re-check codex review / check-review.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (logs / docs / commit messages / code comments / files written — this skill writes none) uses `content_language`; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / status lines / the re-check output rendered in chat) uses `conversation_language`. Code identifiers, file paths, field names, frontmatter keys, and structural prefixes (output section headings, `H1` / `M1` / `L1` / `OQ1`) stay English regardless.

# /check-review — Re-check a review report

Perform "truth re-check + plan design" on the **most recent** review report for the specified model under `## Activity sources.Review reports.Path` of `ai_context/skills_config.md` (typically `logs/review_reports/`). Confirm from the current code whether each finding / risk / open question is still genuinely present, and draft a landing plan.

**Read-only**: no code change, no file written, no log, no commit. The output is a proposal; the user confirms or adjusts, then lands it through `/fix` or `/go`.

Both /full-review and /full-review-team archive one complete report. A
team report uses the host model in the filename and header. Model filters
apply to that host. Always re-check from the archive, including items
omitted from a conversation summary.

`$ARGUMENTS` = model filter keyword, **optional**:
- Empty → no model filter; take the **latest by timestamp** in the directory
- `claude` / `opus` / `sonnet` / `haiku` / `fable` → match host slugs beginning with `opus-`, `sonnet-`, `haiku-` or `fable-`
- `agy` / `gemini` → match `gemini` and slugs beginning with `gemini-`
- `codex` / `gpt` → synonymous aliases; match reports whose slug is `codex` or begins with `gpt-` (codex and the gpt series are one source)
- `gpt-5`, `opus-4-7` and similar concrete slugs → exact match
- Argument given but no match → error out, listing every model slug in the directory with the timestamp of its most recent report

## 0. Pick the file

Read `ai_context/skills_config.md` and apply the contract in its header (file or the `## Activity sources` header missing → stop and report; a listed path that does not exist → stop and report the drift). Then:

1. Enumerate every file matching `## Activity sources.Review reports.Filename pattern` (typically `{YYYY-MM-DD_HHMMSS}_{model}_{slug}.md`) under `## Activity sources.Review reports.Path`
2. Filter per the `$ARGUMENTS` rules above (no argument → no filter)
3. Take the **latest** by descending timestamp — exactly one; several reports are never merged
4. Print: "Selected: `{filename}` (model: {model}, generated: {timestamp})"
5. Directory empty → error out and stop

## 1. Read the report end to end

Read the selected report in full and break it into an item checklist by section name: every entry of `Findings` (High / Medium / Low), `Open Questions / Ambiguities`, `Alignment Summary`, `Residual Risks`, and the suggested landing order under `Recommendations`. Every numbered entry is re-checked, Low included; a one-sentence summary of unnumbered Low observations is not an entry.

## 2. Load the sources of truth

- Core `ai_context/` files: conventions / requirements / architecture / decisions / handoff (if this project's `ai_context/` is structured differently, every `.md` file there)
- `docs/requirements.md`, `docs/architecture/`
- The code files and lines the report references: read the **current** code; do not rely on the report's quoted excerpts
- Commits that landed since the report, to spot entries that may already be fixed: `git log <commit>..HEAD --oneline`, where `<commit>` is the one that added the report (`git log --diff-filter=A --format=%h -- <report>`). A report that is not in git: `git log --since='<report time> <timezone>' --oneline`, with the timezone of `## Timezone`, or git reads the time as local

## 3. Re-check each entry

For each finding / risk / open question, produce:

- **Re-check verdict**: `genuine` / `partially genuine` / `no longer valid` (already fixed / misjudged / version mismatch)
- **Evidence**: the concrete current code / doc file + line number that confirms or refutes the report's description; say whether it is direct evidence or inference
- **Impact assessment**: does it still affect the current main line; should severity be raised / lowered / kept, and why
- **Plan draft** (only for `genuine` / `partially genuine`):
  - which file / function / doc section / schema field / prompt segment to change
  - the change boundary — no incidental refactor, no scope creep
  - risks and rollback path
  - files that must change with it, per the Cross-File Alignment table in `ai_context/conventions.md` (skip when the table does not exist)
- **Dependency ordering**: dependencies on other findings' plans; whether they can share one commit
- **Defer / reject**: "not this round", with the reason (registering it in the todo list happens downstream, through `/fix`; here it is only flagged)

## 4. Output structure

> **Language**: the source report is written in `content_language` and you have just read English code; this output is user-facing → `conversation_language`. Re-echo verbatim `conversation_language=<value>` · `content_language=<value>` from §Language before rendering. Section headings, IDs and file paths stay English.

Output markdown in the conversation, these `##` sections in this order (`/fix` recognises the output by `Source Report` → `Per-Finding Review` → `Proposed Execution Plan`, so keep the names):

1. `## Source Report` — file path, report model, generation timestamp
2. `## Per-Finding Review` — per entry: re-check verdict / evidence / plan draft. Reuse the source report's IDs (`H1` / `M1` / `L1` / `OQ1` …); if the source has none, number in source order and note "IDs backfilled this round". IDs never change after the re-check — a severity adjustment or merge keeps the ID (mark "withdrawn" / "merged into H1")
3. `## Revised Priority` — re-ranked by post-check severity, citing the original IDs
4. `## Proposed Execution Plan` — which items to do this round, commit split, ordering (by ID)
5. `## Deferred / Rejected` — entries and reasons (by ID)
6. `## Open Questions for User` — points needing the user's decision; the source's `OQ` IDs are kept, new ones continue the numbering
7. `## Recommendations` — for reference; the user's decision wins. One flat list, one entry per finding ID and per OQ, each with exactly one disposition word because `/fix` reads the word as written:
   - `**H1** → recommend {fix / todo / skip}: {one-line reason / approach}`
   - `**OQ1** → recommend {adopt <answer> / defer / skip}: {one-line reason}`

   A finding re-checked as `no longer valid` gets `skip`. Before choosing, ask: *Necessary?* (if leaving it is merely cosmetic → `skip` or `todo`) · *Can it be simpler?* (a three-line edit needs no helper, layer, config or flag) · *Outside the source report's scope?* (a "related fix" tacked on beyond this round's target → `todo`)

## 5. Wait for confirmation

After the output, **stop**. Do not enter `/go`, do not write a log, do not change files; the user confirms or adjusts first. From here the user runs `/fix` for triage (bulk-accept the recommendations or decide per finding, with delegation to `/go` or `/do`), or `/go` directly when every item is already decided.

## Constraints

- This is a re-check, not a second review round: add no finding outside the report — unless the report plainly missed a sibling issue with the same root cause, tagged "supplemental to report"
- Neither trust the report where its wording is vague nor reject it without evidence; every conclusion lands on a file + line number
- Divergence between models is itself a signal: when your re-check differs significantly from the report, state the disagreement and let the user adjudicate
