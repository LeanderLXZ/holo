---
description: Initialize the project skeleton — collect language + project answers, then delegate per-file landing to update.md ## Reconcile core. Triggers: /holo:init / initialize project / install skeleton / create an empty project.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (template files landed in the project, the filled-in placeholder values written by Step 5 substitution, the `skills_config.md §Language` values, any in-place translation result produced by Reconcile.Step 2b) uses `content_language`; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / progress-tool entry `content` / `[lang-translate]` progress lines / planned-actions print / `Step N skipped` lines) uses `conversation_language`. Code identifiers, file paths, field names, frontmatter keys, ISO 639-1 codes (`zh`, `en`, etc.), and structural prefixes (`Step N:`, `NEW`, `EXISTING`) stay English regardless. **Note on the bootstrap edge case**: until Step 0 settles `<conversation_language>` (the Step 0 question itself is asked before any settle), the AI follows `auto` semantics (per-turn match the user's most recent message language); from Step 0's answer onward the chosen value governs all subsequent user-facing output in this init run.

# /holo:init — project skeleton initialization

> **After a context compaction only the first part of this file stays loaded.** If the text of the step you are about to run is not in view, re-read this file from disk (`${CLAUDE_PLUGIN_ROOT}/commands/init.md`) before running it. Step 4 runs a SOP that lives in another file — read it from disk when you get there.

Thin user-entry shell around the shared **`## Reconcile core`** SOP defined in `commands/update.md`. The shell asks Step 0 (language axes) + Round 1 (project basics) + Round 2 (directory classification, conditional) **before** invoking Reconcile, so the post-Reconcile substitution (Step 5) has the answers it needs to fill the REQUIRED `<...>` placeholders in the landed templates. Round 3 (Step 6) then decides the first-pass content of `ai_context/architecture.md` + `ai_context/requirements.md`.

**Per-file landing belongs to Reconcile core.** Init does not classify SAME / CONFLICT, resolve conflicts, translate files or copy templates. To change how a file is landed, edit `commands/update.md ## Reconcile core`; do not duplicate it here.

No arguments and no mode flag: an empty directory, existing code and a previously initialized project all go through the same steps.

**Ask rule (Step 0, Step 2, Step 3 when it has input, Step 6, Step 6.5).** Every question these steps list is surfaced through `<ask tool>`, on a fresh init and a re-init alike, even when one answer looks obviously right. A default is shown as the `Recommended` option; it is never applied for the user, and skipping is the user's choice, never yours. Two things sit beside this rule without breaking it: Step 5.4 is a deterministic inferred fill that has no question by design, and Step 3 has nothing to ask when no extra top-level directory was probed. The single AI-driven fallback is in Step 6 (an `Auto-scan` that finds nothing), with the console line stated there.

| Step | Role | Asks | Writes |
|---|---|---|---|
| Step 0 | language axes | 2 questions, always | — |
| Step 1 | pre-check: probe (1.1–1.3) · cross-agent surface (1.4) · plan print (1.5) | 1.4, always | `mkdir -p .agents/skills/` on `Yes` |
| Step 2 | Round 1 — project basics | 4 questions, always | — (answers recorded) |
| Step 3 | Round 2 — classify extra top-level directories | one per directory; skipped when none | — (answers recorded) |
| Step 4 | invoke Reconcile core (`mode="init-post-bootstrap"`) | Reconcile's own | templates, mirror, `--fix`, merges |
| Step 5 | REQUIRED placeholder substitution: 5.1 grep · 5.2 Round 1 + language sinks · 5.3 Round 2 · 5.4 inferred fills | — | landed files, each value as soon as it is ready |
| Step 6 | Round 3 — doc bootstrap for `architecture.md` / `requirements.md` | 2 questions, always | per answer |
| Step 6.5 | email notification offer (opt-in, default No) | 1, always; on `Yes` the `/notify-setup` asks | `.holo.local.json` on `Yes`, written by that skill's script |
| Step 7 | verification 7.1–7.4 + summary print 7.5 | — | — |
| Step 7.5 | decisions migration offer — only when `migration_pending` | 1 | via `/compress-ai-context` |
| Step 8 | commit offer — only when `git status --short` is non-empty | 1 | via `/commit` |

## Progress

Track the steps so a long run cannot lose its place:

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 0 ~ Step 8 before starting (`Step N: <title>`, all `pending`); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. `Step 6.5:` is always registered; insert a `Step 7.5:` entry only when Reconcile's return carries `migration_pending`. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`. Step 7.5 is not a skipped step when `migration_pending` is false — it was never registered.

**<ask tool>**: Claude → `AskUserQuestion` (max 4 questions per call, batch beyond); other runtimes → list questions + options in the response and let the user answer in one pass. Question text and option labels in this file state the intent in English; render them in `conversation_language`.

## Step 0: Language axes (asked first)

Use **<ask tool>** to ask 2 questions — the project-level language config that Step 5.2 writes to disk. ISO 639-1 codes (`en`, `zh`, …) and the `auto` keyword stay English in option text.

1. **Project content language?** — the language of every written artifact the AI produces or maintains in this project: `ai_context/` / `docs/` / `logs/` / commits / README / skill output / new code comments. Accepts any ISO 639-1 code. Default suggestion: `en` (or the conversation language if that is a single ISO 639-1 code).
2. **AI conversation language?** — the language of AI ↔ user turns (`AskUserQuestion` / replies / confirmations). Accepts `auto | <ISO 639-1>`. `auto` follows the user's current-message language per turn. Any explicit value is a hard rule with a single-message escape hatch ("respond in `<other>`"). Default suggestion: `auto`.

Record the choices as `<content_language>` and `<conversation_language>` — used by Step 4 (Reconcile input) and Step 5.2 (the three language sinks).

ISO 639-1 lock: `zh`, not `cn` (country code). Locale variants (`zh-CN`, `zh-TW`) are reserved for a future regional split and rejected for now.

**On re-init** (the project already has `ai_context/skills_config.md §Language` set): show the existing values as the `Recommended` option of each question (alongside the template defaults `en` / `auto`); the user confirms or overrides. Step 5.2 writes the chosen values back, which is a no-op when they are unchanged.

## Step 1: Pre-check (probe + mirror Q)

Purpose: a clear picture of what the target directory looks like, as the basis for the later steps. **No template-file diffing here** — that is Reconcile.Step 1 (path-only inventory) and Reconcile.Step 4 (sentinel-aware drift detection).

**1.1 Working directory basic state**

- `pwd` to confirm the absolute path of the current working directory
- `ls -la` to view the top-level file / directory listing
- `test -d .git && git status --short` to check whether it is a git repo + working-tree state. Dirty → print a warning and do not stop (init commits nothing itself), but advise the user to stash / commit existing changes first: otherwise an opted-in Step 8 commit would hand those pre-existing changes to `/commit` too.

**1.2 Repo content probing** (pre-fills the Round 1 questions)

- Project name candidates (take the first non-empty in priority order):
  1. `name` field in `package.json`
  2. `[project] name` or `[tool.poetry] name` in `pyproject.toml`
  3. `[package] name` in `Cargo.toml`
  4. last segment of module path in `go.mod`
  5. repo root directory name
- One-line description candidates: `description` field of the above manifests; if none → the first sentence of the existing `README.md` opening paragraph
- Git remote URL: `git remote get-url origin 2>/dev/null`
- Main branch: `git symbolic-ref --short HEAD 2>/dev/null` + `git branch --list main master` (default `main`)
- Top-level directory inventory (excluding obvious noise like `.git/` / `node_modules/` / `__pycache__/` / `.venv/`): candidates for the Top-Level Structure of `architecture.md` + the Source / Data contract / Example artifact candidates of `skills_config.md`
- Local timezone: `date +%Z` — context for the plan print and the Step 2 timezone question (its default is stated there)

**1.3 Re-init detection**

Initialized = any of these exists: `CLAUDE.md` at top level · `AGENTS.md` at top level · `ai_context/` directory. If so → re-init path: print one informational hint **before** the Step 1.4 question, then carry on with the user's `/holo:init` invocation.

```
Hint: this project is already initialized. If you only want non-destructive
structural sync after a plugin upgrade (add missing template files /
skills_config fields with `_(TODO)_` stubs, regenerate .agents/skills/ mirror
(when opted in), re-align sentinel-aware drift and missing sections via smart-merge),
`/holo:update` is the lighter tool — it skips the Round 1 / 2 / 3 Q&A and
the REQUIRED `<...>` substitution loop. Both `/holo:init` and `/holo:update`
flow through the same `## Reconcile core` SOP, so the per-file landing
decisions you'll see are identical; continue with `/holo:init` only if you
intend to re-walk the bootstrap questions.
```

**1.4 Ask whether to build the cross-agent surface**

One question gates both `AGENTS.md` (the non-Claude entry doc) and the `.agents/skills/` skills mirror — together the "cross-agent surface" for other AI runtimes. Use **<ask tool>** to ask one question:

> Generate the compatibility files for other AI agents (Codex / Cursor and other non-Claude runtimes)? They are `AGENTS.md` (the entry doc, a mirror of `CLAUDE.md`) and the `.agents/skills/` skills mirror (each skill's `SKILL.md` plus the assets it references; plugin `commands/` are not mirrored). `No` prepares the project for Claude Code only and creates neither.

- `No` (recommended default): the project is Claude-only — neither `AGENTS.md` nor `.agents/skills/` is created. `CLAUDE.md` is created regardless.
- `Yes`: build both. `mkdir -p .agents/skills/` right away, so the empty directory exists before Reconcile.Step 4 runs: drift detection then reports `agents_sync.missing` (one per skill `SKILL.md` + one per bundled skill asset; plugin `commands/` are not mirrored) and Reconcile.Step 5b's `--fix` populates the mirror (`SKILL.md` via `expected_mirror_content()`, assets byte-for-byte). `AGENTS.md` is landed by Reconcile like any template file. Step 7.4 verifies the mirror.

Record the choice as `<other_agents>` (`yes` / `no`); Step 4 passes it to Reconcile. On `no`, `AGENTS.md` is not landed and every `AGENTS.md` action in Steps 5 and 7 is skipped.

**1.5 Print plan**

Aggregate the above into a "planned actions" print:

```
Language config (from Step 0):
  - content_language:      <value>
  - conversation_language: <value>
Cross-agent surface (AGENTS.md + .agents/skills/ mirror): <yes / no>
Probed pre-fill values:
  - Project name candidate: <value>
  - One-line description:   <value>
  - Main branch:            <value>
  - Local timezone:         <value>
  - Top-level directories:  <list>
Re-init detected: <yes / no>
```

## Step 2: Required questions (Round 1)

Use **<ask tool>** to ask 4 questions at once. Values probed in Step 1.2 are the `Recommended` options; the user can pick `Other` to type their own:

1. Project name (for `<project-name>` in CLAUDE.md / AGENTS.md / README.md)
2. **Project primary goal** — one or two sentences naming the project's primary goal (what it is / what problem it solves). Step 5.2 writes this one answer to three sinks.
3. Main branch name (for `ai_context/skills_config.md` §Main branch policy; default `main`)
4. Timezone command template (for `ai_context/skills_config.md` §Timezone). `Recommended` = the value the template ships, `TZ='UTC' date '+%Y-%m-%d_%H%M%S'`; name the local zone probed in Step 1.2 in the question so the user can substitute it through `Other`.

Record answers as `<project_name>`, `<project_goal>`, `<main_branch>`, `<timezone_cmd>`. Do not Edit any file here — the files do not exist yet (Reconcile.Step 3 copies them in Step 4); Step 5 writes after Reconcile has landed the templates.

## Step 3: Top-level directory classification questions (Round 2)

Applies when Step 1.2 found top-level directories beyond `.git/` / `ai_context/` / `docs/` / `logs/`. Use **<ask tool>**, one probed directory per question, at most 4 questions per call (more than 4 directories → batch), and let the user classify each:

- `source` → written into `skills_config.md` §Source directories
- `data-contract` → written into `skills_config.md` §Data contract directories
- `example-artifact` → written into `skills_config.md` §Example artifact directories
- `do-not-commit` → written into `skills_config.md` §Do-not-commit paths
- `skip` → not written into any section

Never classify or skip a directory on the user's behalf. No such directories (the empty-directory case) → `Step 3 skipped (reason: no extra top-level directories detected)` and move to Step 4.

Record the per-directory classifications as `<dir_classifications>` for Step 5.3.

## Step 4: Invoke Reconcile core

Read `## Reconcile core` in `${CLAUDE_PLUGIN_ROOT}/commands/update.md` from disk (the whole section, through `Reconcile.Step 6`) and run it with:

```
mode = "init-post-bootstrap"
target_root = "."                                       # consumer project root (CWD where /holo:init was launched)
plugin_root = "${CLAUDE_PLUGIN_ROOT}"                   # if unset, derive from this command's path back to the plugin root
content_language = <content_language>                   # from Step 0 answer
other_agents = <other_agents>                           # from Step 1.4 answer (yes / no); No → AGENTS.md + mirror excluded
```

It returns the structure defined in `Reconcile.Step 6` there. Init uses `write_counts` (`new_copied` P · `merged` M · `overwritten` N · `kept` K · `failed` Z · `deterministic_fixed` Q), `snapshot_dir`, `remaining_drift` and `translation_log` in the 7.5 summary print, and `migration_pending` in `## Step 7.5`. A Reconcile error arrives with its cause — surface it and stop.

Init does not branch on the project's state; Reconcile's sub-steps cover both. On a fresh directory nearly every file is `NEW` and Reconcile.Step 3 does the bulk of the work. On a re-init the files are `EXISTING`, so the Reconcile.Step 2b translation offer and the Reconcile.Step 5a smart-merge ask can fire exactly as in `/holo:update` — no existing file is overwritten without that ask and its snapshot.

## Step 5: REQUIRED placeholder substitution

> **Language**: disk-bound — the answers were given in conversation, in `conversation_language`; write the filled values into the landed files in `content_language` (translate the gist, do not carry the conversation's language over). The `_(none yet …)_` PROGRESSIVE-marker text, `<placeholder>` literal markers, code identifiers, file paths, field names and ISO 639-1 codes stay as they are.

Purpose: replace the `<...>` REQUIRED placeholders in the landed templates with the answers from Step 0 / Step 2 / Step 3, plus the deterministic inferred fills from Step 1.2's probe. Write each value to disk as soon as its substitution is ready, not in one batch at the end, so an interruption keeps the progress made.

**5.1 Grep pending placeholders**

```bash
python3 <<'PYEOF'
import re, os, glob
files = ['CLAUDE.md', 'AGENTS.md', 'README.md']
for d in ('ai_context', 'docs'):
    if os.path.isdir(d):
        files += sorted(glob.glob(f'{d}/**/*.md', recursive=True))
for f in files:
    if not os.path.isfile(f): continue
    in_fence = False
    in_comment = False
    for i, raw in enumerate(open(f), 1):
        line = raw.rstrip('\n')
        if line.lstrip().startswith('```'):
            in_fence = not in_fence; continue
        if in_fence: continue
        if line.lstrip().startswith('|'): continue       # markdown table row
        if '<!--' in line: in_comment = True
        if in_comment:
            if '-->' in line: in_comment = False
            continue
        cleaned = re.sub(r'`[^`]*`', '', line)           # strip inline code spans
        if re.search(r'<[^>]+>', cleaned):
            print(f'{f}:{i}:{line}')
PYEOF
```

> **Note**: Python rather than `awk` — the Claude Code slash-command rendering layer treats `$0` / `$1` etc. as argument placeholders and strips them, so `$0` (current line) in an awk script becomes empty. Python does not have this gotcha.

Each `<...>` the script prints is a real pending placeholder. It already excludes: (a) format examples inside code fences, (b) markdown table row examples, (c) HTML comments (MAINTENANCE section), (d) doc-reference patterns using `<name>` inside inline code spans. Absent files (`AGENTS.md` when `<other_agents>` = No) are skipped.

**5.2 Round-1 substitution (project basics + language axes)**

Use `Edit` to write the recorded values into the landed files. When `<other_agents>` = No, skip every `AGENTS.md` write below — the file was not landed.

- `<project-name>` → `<project_name>` in `CLAUDE.md` H1 + `AGENTS.md` H1 + `README.md` H1 (occurrences).
- `<project_goal>` → **three sinks**:
  1. `README.md` first-paragraph one-line description.
  2. `.claude-plugin/plugin.json` `description` field — only when a plugin manifest exists in the project (most consumer projects have none; skip silently when absent).
  3. `ai_context/project_background.md §Goal` section body.
- `<main_branch>` → `ai_context/skills_config.md §Main branch policy` `Main branch:` bullet.
- `<timezone_cmd>` → `ai_context/skills_config.md §Timezone` `Command template:` bullet.

**Language config write-back (three sinks)** — write `<content_language>` and `<conversation_language>` into:

1. `ai_context/skills_config.md §Language` (the canonical source) — the gap-territory bullets outside the sentinel block.
2. `CLAUDE.md §Language` — the gap-territory backticked bullets `- \`content_language: <value>\`` + `- \`conversation_language: <value>\``, positioned OUTSIDE the `<!-- holo:section start/end -->` block (the read-cache for the AI's session-start awareness).
3. `AGENTS.md §Language` — byte-identical to `CLAUDE.md §Language` except the Sync-section title direction.

All three carry the same two values. When the chosen values already equal what is on disk the write is a no-op — still verify that the lines exist and hold the chosen values.

**This write is what lands the user's Step 0 choice — never skip it on the grounds that Reconcile.Step 5b covers it.** The script behind `--fix` never sees the Step 0 answers: it only syncs `CLAUDE.md` / `AGENTS.md` toward whatever `skills_config.md` holds on disk at that moment — the shipped template values on a fresh init, the previous values on a re-init. Whether Reconcile reported a `claude_agents_lang_drift` finding says nothing about the user's choice.

**5.3 Round-2 substitution (top-level directory classifications)**

For each entry in `<dir_classifications>`, use `Edit` to append to the matching `skills_config.md` section's bullet list:

- `source` → `## Source directories`
- `data-contract` → `## Data contract directories`
- `example-artifact` → `## Example artifact directories`
- `do-not-commit` → `## Do-not-commit paths`

`skip` entries are written nowhere. When every probed directory was classified `skip`, the four sections keep their `(none)` bullets.

**5.4 Inferred fills (no questioning, write directly)**

Deterministic fills from the Step 1.2 probe — no ask, no discretion.

- **Top-Level Structure of `architecture.md`**: expand the Step 1.2 top-level directory inventory into `- \`<dir>/\` — <inferred one-line description>` bullets; where no description can be inferred, leave it blank for the user rather than leaving a `<...>` token (7.1(a) gates on zero residue). This seed is the baseline whatever Step 6 Q1 picks: `Auto-scan` / `Manual input` fill the other sections on top of it; `Skip for now` leaves it as the section's content while the other sections keep their `_(none yet — ...)_` markers.
- **Default priority of `instructions.md §Read Scope`**: add existing `docs/` / top-level `README.md` (if any) as bullets under the "Project-specific default-priority paths" user-territory list. When nothing is inferrable, keep the list's template `_(none yet — ...)_` marker — do not replace it with an empty list.

## Step 6: Doc bootstrap questions (Round 3)

Purpose: the user decides whether `ai_context/architecture.md` and `ai_context/requirements.md` get an AI-survey first draft, a user-provided first pass, or keep their template `_(none yet — ...)_` markers for later progressive fill.

Use **<ask tool>** to ask 2 questions at once:

**Q1 — `ai_context/architecture.md` how should it be filled?**

- **`Auto-scan project` (recommended on existing codebases)**: survey the file tree + top-level directories + key entry-point files + manifest files (package.json / pyproject.toml / etc.) and draft content into the file's sections (`## System Layers` / `## Key Boundaries` / `## Runtime / Entry Points` — Top-Level Structure is already seeded by Step 5.4). Sections that cannot be confidently inferred keep their `_(none yet — ...)_` markers.
- **`Manual input`**: the user types a paragraph or bullet outline; distribute it into sections by section semantics and leave the rest as `_(none yet — ...)_` markers.
- **`Skip for now` (recommended on empty / scaffold-only projects)**: no write; sections keep their template markers. `## Top-Level Structure` keeps the Step 5.4 baseline.

**Q2 — `ai_context/requirements.md` how should it be filled?**

- **`Auto-scan project`**: best-effort — look for README "Requirements" / "Features" / "Functional spec" sections, an existing `docs/requirements.md`, or specification-style files in the repo, and draft a compressed index pointer block. Requirements are intent, not code, so this works only when the repo already has requirements prose; for most fresh / code-only projects `Skip for now` is the better default.
- **`Manual input`**: the user provides text; land it in `## Sections` with the appropriate pointer structure.
- **`Skip for now` (recommended default)**: no write; the section keeps its template `_(none yet — ...)_` marker.

After both answers, **immediately** use `Edit` to write to disk, in `content_language` (a `Manual input` answer arrives in the conversation's language — translate it). Auto-scan fallback, the one case where you fall back to `Skip for now` without the user picking it: when the survey is too thin to populate even one section, leave the markers and print `[round-3] auto-scan produced no actionable content for <file>; falling back to _(none yet)_ marker.` — the console line is what keeps the fallback visible. It does not extend to any other round.

## Step 6.5: Email notification offer

Opt-in, off by default, and the only time holo raises the subject: afterwards the setting changes only when the user runs `/notify-setup`. It sits after Step 4 because Reconcile is what guarantees the `*.local.json` ignore rule the config file relies on.

**<notify>** = `${CLAUDE_PLUGIN_ROOT}/skills/notify-setup/scripts/holo_notify.py`. Run `python3 <notify> status` first; its `enabled:` line picks the question.

Use **<ask tool>** to ask one question — send this project's job events (`/go` started / entered a phase / needs a person / completed / failed) to you by email? State in the question that it is a per-machine setting kept in a git-ignored `.holo.local.json`, and that sending needs SMTP settings in environment variables.

- **Not enabled yet** → `No` (recommended default) / `Yes`.
  - `No` → nothing is written; print one line: notifications stay off, `/notify-setup` turns them on later.
  - `Yes` → read `${CLAUDE_PLUGIN_ROOT}/skills/notify-setup/SKILL.md` from disk and run its Steps 2–4 with **Enable** as the Step 2 answer: its ask collects the address; do not ask again whether to enable.
- **Already enabled** (a re-init) → `Keep as is` (recommended) / `Change`. `Change` runs `/notify-setup` from its Step 2.

That skill's refusal path (config path not git-ignored) ends the skill, not the init: report it and continue with Step 7. Record the outcome as `<notify_state>` — `off`, or `on → <address>` plus whether the test mail went out — for the 7.5 summary.

## Step 7: Wrap-up verification + final print

> **Language**: Steps 4–6 just wrote `content_language` files and the checks below print English tool output. Before the report, re-echo verbatim `conversation_language=<value>` · `content_language=<value>` (the Step 0 answers). The verification report, the summary and the Step 7.5 / Step 8 asks are user-facing → `conversation_language`; file paths and ISO 639-1 codes quoted in them stay verbatim.

**7.1 Placeholder / marker residue scan**

Three categories; only (a) gates completion:

(a) Re-run the Step 5.1 grep and list any remaining `<...>` — **the count must be 0**. REQUIRED `<...>` blocks are filled by Step 0 + Step 2 + Step 5.4 + the Step 6 `Auto-scan` / `Manual input` paths; PROGRESSIVE sections never had `<...>` (they ship with `_(none yet — ...)_` markers). If > 0 → error and stop: a Step 2 / Step 5.4 / Step 6 write missed its target file — a bug, not user discretion.

(b) PROGRESSIVE marker inventory — `grep -rn '_(none yet — delete this marker once content is added)_' CLAUDE.md AGENTS.md ai_context/ docs/ 2>/dev/null` lists every PROGRESSIVE section still empty. Informational only: these are intentional empties and do not gate completion. Print them as one block so the user sees the remaining onboarding surface.

(c) Legacy short-TODO scan — `grep -rn '_(TODO — skipped at /holo:init' CLAUDE.md AGENTS.md ai_context/ docs/ 2>/dev/null` finds markers left by the pre-three-bucket schema. On a fresh `/holo:init` this must be 0. On a re-init of a project initialized under the old schema it may be > 0; show them so the user can copy the corresponding `<...>` guidance back from the plugin template or fill in real content.

**7.2 skills_config.md self-check**

`Read` `ai_context/skills_config.md` and check that all required section headers exist — every `## ` header of `${CLAUDE_PLUGIN_ROOT}/templates/project-skeleton/ai_context/skills_config.md` is required. Any header missing → when `ai_context/skills_config.md` is a `sentinel_layout_drift` entry in Reconcile's `remaining_drift` (the user kept it unmerged at Q-conflict), warn — name the missing headers and say that skills reading them stop until this file is smart-merged — and continue; otherwise error and stop (Reconcile or Step 5 damaged the file).

**7.3 CLAUDE.md / AGENTS.md sync check** (only when `<other_agents>` = Yes)

Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/holo_update_check.py" --json --other-agents yes` once — 7.4 reads the same output — and check `claude_agents.unexpected_diffs`. Do not hand-diff the pair: the template pair differs by design on several lines (title, the "auto-loaded by" line, the sync section), and the script already treats those as expected. Empty → pass. Non-empty → warn and list each entry (Step 5 updated only one side, or smart-merge wrote asymmetrically).

**7.4 `.agents/skills/` mirror verification** (only when `<other_agents>` = Yes)

Verify that Reconcile.Step 5b's `--fix` populated the mirror: from the 7.3 script output (`--json --other-agents yes`), assert `agents_sync.stale / missing / asset_orphan` are all empty (this covers each `SKILL.md` and its bundled assets — `stale` / `missing` carry `source_type="asset"` items). `agents_sync.orphan` is not required empty — orphans are kept by design (`commands/update.md` Reconcile.Step 4); show any as informational. Any other inconsistency → error listing the diverging paths, and stop.

**7.5 Summary print**

```
✅ /holo:init complete

Templates landed (via Reconcile core):
  - new_copied:          <P>
  - smart-merged:        <M>     # re-init path only
  - overwritten:         <N>     # re-init path only
  - kept (no merge):     <K>     # re-init path only
  - failed-after-retry:  <Z>     # surface staging output if > 0
Deterministic --fix counts (mirror generation + section/field appends + gitignore sync + lang-bullet sync etc.): <Q>
Snapshot:                 <snapshot_dir or "(none — fresh init or no smart-merge writes)">
Translation log:          <count> work items processed during Reconcile.Step 2
Remaining drift:          <count; then one line per `remaining_drift` entry: category + detail. Omit the row when empty>
Email notification:       <notify_state from Step 6.5>

Progressive sections still empty (M items; fill as the project evolves):
  <list from 7.1(b)>

Suggested next steps:
  1. Fill in remaining PROGRESSIVE sections — recommend starting with ai_context/project_background.md + handoff.md
  2. Commit the skeleton — Step 8 below offers this interactively (chains into /commit); committing the skeleton first, then filling content in increments, keeps a cleaner git history
  3. Maintain the project subsequently via /go / /commit / /todo-add etc. skills
  4. After future plugin upgrades, run /holo:update to re-sync (same Reconcile core, lighter shell)
```

## Step 7.5: Decisions migration offer (conditional)

Runs only when Reconcile's return carries `migration_pending` (Reconcile.Step 5c found `decisions_fat_format` entries). That happens only when `/holo:init` ran over an existing project whose `ai_context/decisions.md` predates the two-tier format; a fresh skeleton never triggers it.

Use **<ask tool>** to ask one question — `ai_context/decisions.md` has N entries that do not fit the two-tier index form (old single-file entries never migrated, or entries whose text grew back past the 200-character ceiling); migrate them now?

1. **Migrate now (Recommended)** — chain into the **`/compress-ai-context`** skill; its Step 1 probe re-detects the entries and its Step 4.5 runs the migration under its own snapshot + numbering-lockstep machinery. User-chosen handoff — `/holo:init` itself never rewrites decisions entries. The chained run's own commit ask may be declined; Step 8 below covers every write of this whole run.
2. **Later, manually** — print one line: the entries are left as they are; run `/compress-ai-context` later to migrate; `/holo:update` offers this again on every run until it is done.

Same contract and rationale as `/holo:update` Step 3.5 (an explicit user gate is required).

## Step 8: Commit offer

After Step 7's wrap-up (and Step 7.5's chain, when it ran), offer to land the skeleton this run produced. `/holo:init` itself never runs `git add` / `git commit`.

**Guard**: run `git status --short`. Empty (e.g. a re-init that landed no changes) → nothing to commit: print `Step 8 skipped (reason: no changes to commit)` and end. Non-empty → ask.

Use **<ask tool>** to ask one question — `/holo:init` has generated the project skeleton; commit it now?

1. **Commit now (Recommended)** — chain into the `/commit` skill: the commit goes through its change-validity and tracking-state safety net (do-not-commit paths, large files, logical splitting) and its own prompts. The user's pick is the gate — hand off directly, do not re-confirm.
2. **Later, manually** — no commit this run; print one line reminding the user they can run `/commit` later (committing the skeleton before filling PROGRESSIVE sections keeps a cleaner history).

## Constraints

- **Do not touch non-template files**: existing files outside the template paths are left alone, by this shell's own writes (Steps 5 and 6) as well as by Reconcile (whose Step 2b language scan is limited to its canonical manifest). The one file outside the template set is the git-ignored `.holo.local.json`, written only on the user's `Yes` in Step 6.5 and only by the `/notify-setup` script.
- **Placeholder marker conventions (three-bucket schema)**:
  - **REQUIRED** `<...>` syntax: filled by Step 0 (Language) or Step 2 (Project basics) or Step 5.4 (deterministic AI-infer) or the Step 6 `Auto-scan` / `Manual input` paths. Step 7.1(a) gates residue = 0.
  - **PROGRESSIVE** `_(none yet — delete this marker once content is added)_` line: the template ships with this marker; the user deletes it when adding first content. Not reported as drift, not gated.
  - **INFERRED**: same `<...>` syntax as REQUIRED, filled by Step 5.4 from probed repo state without a user ask.
  - The grep / Edit logic relies on this convention; do not introduce other forms like `{{...}}` / `$VAR`.
