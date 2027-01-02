---
description: Project sync check after a plugin upgrade — template inventory + drift detection + 3-bucket dispatch (smart-merge / deterministic --fix / display-only). Triggers: /holo:update / plugin upgraded / sync holo update / check whether holo is up to date.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (regenerated `.agents/skills/` mirror files, `_(TODO — added by /holo:update)_` markers appended to `skills_config.md`, any in-place file edits) uses `content_language`; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / progress-tool entry `content` / drift-category report / final summary / `Auto-fix all` / `Skip all` confirmations) uses `conversation_language`. Code identifiers, file paths, field names, frontmatter keys, JSON keys returned by `holo_update_check.py` (`missing_section`, `lang_mirror_drift`, `agents_sync.stale`, `legacy_skip_marker`, etc.), and structural prefixes (`Step N:`, `DRIFT:`, `OK:`) stay English regardless.

# /holo:update — project sync check after plugin upgrade

> **After a context compaction only the first part of this file stays loaded.** If the text of the step you are about to run is not in view, re-read this file from disk (`${CLAUDE_PLUGIN_ROOT}/commands/update.md`) before running it.

Thin user-entry shell around the shared **`## Reconcile core`** SOP defined later in this file — the 6-sub-step per-file landing protocol that `/holo:update` calls with `mode="update"` and `/holo:init` Step 4 calls with `mode="init-post-bootstrap"`. The shell adds the plugin-upgrade framing: plugin name + version, the init-presence gate, the final print, the migration and commit offers. No arguments.

Rules that hold for the whole run:

- **Detection and fix rules live only in `${CLAUDE_PLUGIN_ROOT}/scripts/holo_update_check.py`.** Nothing in this file re-implements them — no custom grep or comparison, no added filter or exclusion. A mis-detected case is fixed in the script.
- **Plugin-owned content is updated; user territory is preserved.** Plugin-owned = sentinel blocks, plugin canonical sections, the mirrored `.agents/skills/`. User territory = everything outside `<!-- holo:section start/end -->` blocks plus user-added non-marker headings (`${CLAUDE_PLUGIN_ROOT}/docs/architecture/section-version-sentinel.md`).
- **This command never runs `git add` / `git commit`.** Step 4 offers a handoff to `/commit`.

| Step | Role | Asks | Writes |
|---|---|---|---|
| Step 0 | read `## Language` + `## Tmp directory` (fallbacks; never stops) | — | — |
| Step 1 | pre-check: plugin info · init gate · dirty-tree warning · cross-agent surface | 1.4, always | `mkdir -p .agents/skills/` on `Yes` |
| Step 2 | invoke Reconcile core (`mode="update"`) | Reconcile's own, below | Reconcile's own, below |
| Reconcile.Step 1 | template inventory, path-only | — | — |
| Reconcile.Step 2 | language alignment: 2a template side · 2b consumer side · one parallel translation batch | 2b, once, only on mismatch | tmp-translated templates; in-place translation (clean tree, after a snapshot) |
| Reconcile.Step 3 | copy `NEW` template files | — | new files |
| Reconcile.Step 4 | drift detection (`--json`) → three buckets | — | — |
| Reconcile.Step 5 | dispatch in the order 5b `--fix` → 5a smart-merge → 5c display-only | one batched call (Q-conflict + Q-fixable); 5a Layer 2 / Layer 3 / failure asks | `--fix` writes; snapshot, then merge or overwrite |
| Reconcile.Step 6 | return the structure to the caller | — | — |
| Step 3 | final print (or the in-sync line, then end) | — | — |
| Step 3.5 | decisions migration offer — only when `migration_pending` | 1 | via `/compress-ai-context` |
| Step 4 | commit offer — only when this run changed files | 1 | via `/commit` |

## Progress

Track the steps so a long run cannot lose its place:

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 0 ~ Step 4 before starting (`Step N: <title>`, all `pending`); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Insert a `Step 3.5:` entry only when Reconcile's return carries `migration_pending`. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`. Step 3.5 is not a skipped step when `migration_pending` is false — it was never registered.

**<ask tool>**: Claude → `AskUserQuestion` (max 4 questions per call, batch beyond; max 4 options per question); other runtimes → list questions + options in the response and let the user answer in one pass. Question text and option labels in this file state the intent in English; render them in `conversation_language`.

## Step 0: Load skills config

Read `ai_context/skills_config.md` for the two sections this command uses. The stop-on-missing-header contract other skills apply does not apply here: repairing a missing file or header is this command's own job (Reconcile.Step 3 copies a missing file, Reconcile.Step 5 restores a missing section), so both sections have a fallback and nothing in this step stops the run.

- `## Language` → `content_language` (Reconcile input; the script reads the same bullet itself to pick the template baseline) and `conversation_language`. File, section or bullet missing → `content_language=en`, `conversation_language=auto` — the script's own fallback.
- `## Tmp directory` → `<tmp_root>` for Reconcile.Step 2a and Step 5a; its value and fallback are stated at Reconcile.Step 2a.

When a fallback was used, say which in one line.

## Step 1: Pre-check

**1.1 Plugin info**

- Resolve `${CLAUDE_PLUGIN_ROOT}` (if unset, the script derives it from its own path; on failure stop and report).
- Read `name` + `version` from `${CLAUDE_PLUGIN_ROOT}/.claude-plugin/plugin.json`, print `Checking project against <name> v<version>...`

**1.2 Whether the project has been initialized by /holo:init**

Initialized = any of these exists: `CLAUDE.md` at top level · `AGENTS.md` at top level · `ai_context/` directory. None present → print `Project has not been initialized — run /holo:init first` and exit (no error, normal return).

**1.3 Working tree status**

`git status --short` (an error means: no git repository); dirty → note which files, print a warning but do not stop (nothing is committed by this command; Reconcile.Step 2b has its own clean-tree gate for in-place translation).

**1.4 Cross-agent surface question**

Probe the current state first: `test -f AGENTS.md` (and `test -d .agents/skills`). Use **<ask tool>** to ask one question, with the **presence-based default** as the `Recommended` option:

> Maintain the compatibility files for other AI agents (Codex / Cursor and other non-Claude runtimes)? They are `AGENTS.md` (the entry doc) and the `.agents/skills/` skills mirror.

- `Yes` — create (if missing) and sync `AGENTS.md` + the `.agents/skills/` mirror this run. **Recommended when `AGENTS.md` already exists.**
- `No` — leave them out of scope: don't create, and don't touch a present `AGENTS.md` / mirror this run. **Recommended when `AGENTS.md` is absent.**

Record the answer as `<other_agents>` (`yes` / `no`). On `Yes` with `.agents/skills/` absent, `mkdir -p .agents/skills/` before Step 2 so Reconcile's mirror sync sees it (same pre-create as `/holo:init` Step 1.4). This question is always asked; a run with zero drift still ends quietly after Reconcile returns.

## Step 2: Invoke Reconcile core

Call the **`## Reconcile core`** SOP below with:

```
mode = "update"
target_root = "."                                       # consumer project root (or absolute path if /holo:update ran from a subdir)
plugin_root = "${CLAUDE_PLUGIN_ROOT}"
content_language = <Step 0 content_language>
other_agents = <other_agents>                           # Step 1.4 answer (yes / no)
```

It returns the structure defined in `Reconcile.Step 6`. Carry it to Step 3 (and `migration_pending` to Step 3.5). A Reconcile error (sub-step IO failure, sub-agent dispatch failure, non-zero script exit) arrives with its cause — surface it and stop; do not swallow it.

## Step 3: Final print

> **Language**: Reconcile just wrote `content_language` files and handed back English keys and script output. Before printing, re-echo verbatim `conversation_language=<value>` · `content_language=<value>` (the Step 0 values). The summary, the next-steps text and the Step 3.5 / Step 4 asks are user-facing → `conversation_language`; JSON category keys and file paths quoted in them stay verbatim.

**In sync** — when every `fix_counts` counter is 0 and `fix_counts.orphan_kept` is empty AND the smart-merge dispatch list was empty AND `remaining_drift` is empty AND Reconcile wrote nothing else (`write_counts.new_copied` is 0 and no in-place translation ran) → print `✅ Project is in sync with <name> v<version>; nothing to do.` and end the run. Steps 3.5 and 4 do not run: nothing was written, and `migration_pending` is necessarily false (fat findings would have made `remaining_drift` non-empty).

Otherwise build the final print from the `Reconcile.Step 6` return:

```
✅ /holo:update complete

Plugin: <name> v<version>
.agents/skills/:    regenerated=A | created=B | deleted=C
Templates:          template_copied=D | section_appended=E | field_appended=F
Gitignore:          gitignore_appended=G
CLAUDE/AGENTS:      lang_fixed=H | <OK / U cross-sync warnings (manual fix needed)>
Smart-merge:        files_merged=M | files_overwritten=N | files_kept=K | files_failed_after_retry=Z
Snapshots:          <one line per path in `snapshot_dirs`, or "(none)">
Remaining drift:    <count; then one line per `remaining_drift` entry: category + detail. Omit the row when empty>

Suggested next steps (only when there are _(TODO)_ appends, manual sync, or smart-merge failures):
  1. Review `_(TODO — added by /holo:update)_` markers and fill in actual content as needed
  2. If CLAUDE.md ↔ AGENTS.md have unexpected diffs, manually sync them and rerun diff to verify
  3. If smart-merge surfaced any failed-after-retry files (Z > 0), inspect the staging output the smart-merge dispatch saved + the snapshot, then resolve manually
```

Mapping:

- `write_counts.merged / overwritten / kept / failed` → `M / N / K / Z`.
- `fix_counts.regenerated / created / deleted / template_copied / section_appended / field_appended / gitignore_appended / claude_agents_lang_fixed` → `A / B / C / D / E / F / G / H`.
- `write_counts.new_copied` (non-zero when the plugin upgrade added template files) is added into `template_copied=D` for display — both mean "new template file landed".
- `U` = number of `claude_agents.unexpected_diffs` entries in `remaining_drift`.
- A name in `fix_counts.own_replaced` prints as `⚠️ your own skill <name> was replaced by holo's; your files: <fix_counts.snapshot_dir>/.agents/skills/<name>/`.
- An orphan entry in `remaining_drift` prints as `ℹ️ orphan skill kept (never deleted): <name> at <target_path> (manual cleanup if unwanted)`.

Landing the changes is Step 4's interactive offer; do not print a separate `/commit` reminder here.

## Step 3.5: Decisions migration offer (conditional)

Runs only when Reconcile's return carries `migration_pending` (Reconcile.Step 5c found `decisions_fat_format` entries).

Use **<ask tool>** to ask one question — `ai_context/decisions.md` has N entries that do not fit the two-tier index form (old single-file entries never migrated, or entries whose text grew back past the 200-character ceiling); migrate them now?

1. **Migrate now (Recommended)** — chain into the **`/compress-ai-context`** skill. Its Step 1 probe re-detects the fat entries and its Step 4.5 runs the migration under its own machinery (snapshot → verbatim move to `docs/decisions.md` → index distillation → numbering-lockstep gate). This is a user-chosen handoff: `/holo:update` itself never rewrites decisions entries, and the chained skill's own asks and gates apply. That run ends with `/compress-ai-context`'s own commit ask — declining there is fine, Step 4 below covers every write of this whole run.
2. **Later, manually** — print one line: the entries are left as they are; run `/compress-ai-context` later to migrate; `/holo:update` offers this again on every run until it is done.

Why the gate sits here: the migration is irreversible LLM semantic work on user-territory content, so it needs an explicit user decision, and offering it in the flow restores conformance in one pass instead of leaving a printed pointer for the user to notice.

## Step 4: Commit offer

After Step 3's summary (and Step 3.5's chain, when it ran), offer to land what this run wrote.

**Guard**: this run wrote, changed or deleted no file (all its counts are 0, and Step 3.5 changed nothing), or `git status --short` is empty → print `Step 4 skipped (reason: no changes to commit)` and end. Otherwise ask, and name this run's files.

Use **<ask tool>** to ask one question — this `/holo:update` run wrote changes; commit them now?

1. **Commit now (Recommended)** — chain into the `/commit` skill for this run's files only; other changes in the tree are not its work. The commit goes through its change-validity and tracking-state safety net (do-not-commit paths, large files, logical splitting) and its own prompts. The user's pick is the gate — hand off directly, do not re-confirm.
2. **Later, manually** — no commit this run; print one line reminding the user they can run `/commit` (then `/forward` / `/push`) later.

## Reconcile core

Shared SOP: `/holo:update` Step 2 and `/holo:init` Step 4 both run it, and neither shell duplicates it.

> **Language**: the caller owns the axes (`/holo:update`: `skills_config.md §Language`; `/holo:init`: its Step 0 answers) and passes `content_language` in. Everything Reconcile writes to disk follows `content_language`. Its asks, the bucket-3 print and the `[lang-translate]` lines are user-facing → the caller's `conversation_language`.

> **Every sub-agent brief ends with** (Step 2 translation chain and Step 5a smart-merge alike): (a) "Reply in `conversation_language`=`<value>`; write any disk artifacts in `content_language`=`<value>`" — sub-agents do not inherit the axes, and the end of the brief is where they hold best; (b) the files it reads, by path — nothing else is loaded. Model and effort per `CLAUDE.md` / `AGENTS.md` §Delegation, never above your own: the translation writer and its reviewers can go one tier down; the glossary check takes the smallest; the smart-merge agent that merges user content (Agent 1) inherits yours; its reviewers can go one tier down.

**Signature**:

```
Reconcile(target_root, plugin_root, mode, content_language, other_agents) →
  { write_counts: { merged, overwritten, kept, failed, new_copied, deterministic_fixed },
    fix_counts,
    snapshot_dirs,
    remaining_drift,
    migration_pending,
    translation_log }
```

**Inputs**:
- `target_root` — consumer project root (absolute path or `.`).
- `plugin_root` — `${CLAUDE_PLUGIN_ROOT}`.
- `mode` — `"update"` or `"init-post-bootstrap"`. The only difference: `init-post-bootstrap` expects many `NEW` files (the skeleton is being landed), `update` expects most files present (`NEW` > 0 means the plugin added files since the last init).
- `content_language` — ISO 639-1 code, the consumer's target language.
- `other_agents` — `"yes"` | `"no"`, the caller's cross-agent-surface answer (`AGENTS.md` + `.agents/skills/` mirror). It acts in two places: the Step 1 inventory and the script `<flags>` stated in Step 4. Default `"yes"`.

**Precondition** (the caller enforces it): the project is initialized — at least one of `CLAUDE.md` / `AGENTS.md` / `ai_context/` exists.

**Left to the caller**: loading `skills_config.md`, the pre-check, the user Q&A (project name, Round 1 answers, …), and every final print — Reconcile returns values and prints no summary.

**Errors**: a sub-step IO failure, a sub-agent dispatch failure or a non-zero script exit stops Reconcile and goes back to the caller with its cause. A failed translation item is not an error (Step 2 isolates it).

### Reconcile.Step 1 — Template inventory

Walk `${plugin_root}/templates/project-skeleton/` (canonical EN tree; per-language variants are resolved per file in Step 2a, not here).

For each template file (path relative to `templates/project-skeleton/`):

- Consumer path = `<target_root>/<rel>`.
- Path-only check: status `NEW` (consumer path absent) or `EXISTING` (present). Do not read content or detect language here — that is Step 2 / Step 4.
- **When `other_agents == "no"`, leave `AGENTS.md` out of the inventory.** It is then neither language-aligned (Step 2b) nor copied (Step 3).

Output: an inventory list `[(rel, status, source_canonical_path), ...]`.

### Reconcile.Step 2 — Language alignment (collected then full-parallel dispatch, no batch_size cap)

Bring two sides into `content_language`. Translation work uses **the 4-agent translation chain**, one chain per file: Phase 1 — the Semantic fidelity agent translates and self-checks; Phase 2 — three reviewers in parallel against Phase 1's output (Glossary / Structure / Back-translation); all must pass, otherwise the item fails.

**Step 2a — plugin template side (per template file)**. Resolve the language variant:

1. Prefer `${plugin_root}/templates/project-skeleton.${content_language}/<rel>` when the variant directory exists AND the file is present in it.
2. Fall back to canonical `${plugin_root}/templates/project-skeleton/<rel>` when `content_language == "en"` OR when neither variant nor canonical is in the target language (canonical is always EN).
3. When `content_language != "en"` AND no `.${content_language}/` variant ships in the plugin AND the canonical EN file is therefore the source → schedule an **on-the-fly translation** work item. Its output goes to `<tmp_root>/<YYYY-MM-DD>_<HHMMSS>/templates/<rel>`.

`<tmp_root>` comes from `skills_config.md ## Tmp directory`: the `Smart-merge tmp root:` value joined with `target_root` (template default `./tmp/holo/`). File or section absent, or `(none)` → `${TMPDIR:-/tmp}/holo-tmp-<YYYY-MM-DD>_<HHMMSS>/` with a one-line warning.

Every `<YYYY-MM-DD>_<HHMMSS>` stamp in these tmp paths is UTC (`date -u '+%Y-%m-%d_%H%M%S'`), not the `## Timezone` clock — the same clock as the `take_snapshot` directories, so one run's staging and snapshot paths line up.

Result per template file: a `resolved-template-path` in `content_language` (canonical, variant, or tmp-translated).

**Step 2b — consumer existing-file side** (per Step 1 `EXISTING` file). Restrict to the **canonical manifest**: `CLAUDE.md`, `AGENTS.md`, `ai_context/**/*.md`, `docs/todo_list.md`, `docs/architecture/**/*.md`. Do not scan user business docs.

For each such file:

- CJK ratio = `(count of 一-龥 chars) / (count of all non-whitespace chars)`. `> 10 %` → the file is `zh`; `≤ 10 %` → `en`. The threshold sits low on purpose: paths, identifiers and sentinel markers count as non-CJK, so a zh file can fall well below 30 %, while an en file stays near 0 %.
- Detected language ≠ `content_language` → add to `mismatch_list`.

If `mismatch_list` is non-empty, **ask once** via `<ask tool>`:

> Detected `N` template-manifest file(s) in language `<detected>` that do not match the target `content_language=<content_language>`. Translate them in place to `<content_language>` before continuing?

- **`Yes — translate`** (recommended for clean state): one in-place translation work item per mismatched file.
- **`No — keep existing language`** (mixed state accepted): skip; the files keep their language. A mismatch alone is not a smart-merge trigger (`${plugin_root}/docs/architecture/smart-merge.md` §Trigger conditions); such a file still surfaces `sentinel_layout_drift` at Step 4 if its sentinel structure drifted independently.
- **`Show files`** (informational): print the file list with detected language + per-file CJK ratio, then re-ask the Yes/No question.

**Before the first write on the Yes path**: `git status --short` prints files → stop: "Working tree is dirty. Commit or stash (`git stash -u`) your changes first, then re-run `/holo:update` (or `/holo:init`)"; there is no `--force` escape. Otherwise call `take_snapshot(target_root, slug="holo-reconcile-translate", file_paths=<mismatch_list>)` of `${plugin_root}/scripts/holo_update_check.py`, always: git cannot bring back a file it ignores, and there may be no repository.

**en/zh only**: the CJK heuristic is binary. When `content_language` is neither `en` nor `zh`, Step 2b is skipped silently and the mixed state is accepted as on the No path; per-file mismatch then shows at Step 4 as `sentinel_layout_drift` for the maintainer to reconcile by hand.

**Dispatch**: collect ALL work items from Step 2a (template translations) and the Step 2b Yes path (in-place translations) into one pool and dispatch them in ONE parallel batch — no `batch_size` cap; runtime / quota guards take over if concurrency saturates. Each item is a self-contained chain that parallelizes its own Phase 2.

**Failure isolation**: one failed item does not block its siblings — collect every result, then surface the failure set after the batch:

- 2a failure (template translation failed its gate) → mark that `resolved-template-path` as `<canonical-EN-fallback-with-warning>`; the file flows into Step 3 / Step 4 with a `<!-- TRANSLATED BY /holo:update AT YYYY-MM-DD; please run /full-review for quality audit -->` banner header. Canonical EN is the structural authority and the next `/full-review` is the escalation path.
- 2b failure (in-place translation failed its gate) → the consumer file is not touched (the draft was in memory only and is discarded). The file flows into Step 4 in its original language; sentinel-aware findings surface there for the user to reconcile.

Every work item, success or failure, is logged in `translation_log`, returned in Step 6.

**Glossary limitation**: the Glossary reviewer is a no-op when `${plugin_root}/scripts/translation_glossary.md` does not cover the target language (non-en / non-zh). Known limitation; the maintainer extends the glossary append-only.

**Progress indicator**: emit one `[lang-translate]` line per minute (or per phase transition / file completion, whichever comes first) so a wait is not mistaken for a freeze:

```
[lang-translate] processing <rel> phase 1/2: translating (Semantic fidelity) ... elapsed Mm Ss
[lang-translate] processing <rel> phase 2/2: 3 reviewers in flight (glossary / structure / back-translation) ... elapsed Mm Ss
```

### Reconcile.Step 3 — NEW file copy

For each Step 1 `NEW` file:

- Copy from Step 2a's `resolved-template-path` to `<target_root>/<rel>` (`mkdir -p` the parent first when absent).
- The copy keeps `<...>` REQUIRED placeholders and PROGRESSIVE markers verbatim. Substituting REQUIRED placeholders is the **caller's** job after Reconcile: `/holo:init` Step 5 fills them from its Q&A; `/holo:update` does not substitute (it collects no answers).

Increment `write_counts.new_copied` per file copied.

### Reconcile.Step 4 — Drift detection

Run on the state Steps 2 and 3 left:

```bash
python3 "${plugin_root}/scripts/holo_update_check.py" --target <target_root> --plugin-root <plugin_root> --json <flags>
```

**`<flags>` — identical on all three script invocations of this run** (this `--json`, Step 5b's `--fix --json`, Step 5b's post-fix `--json`):

- `--other-agents <other_agents>`. On `no` the script excludes `AGENTS.md` + the `.agents/skills/` mirror from every check, so `--fix` neither recreates `AGENTS.md` as `missing_template` nor touches a present mirror. Leaving the flag off one invocation would re-flag `AGENTS.md` and contradict the Step 1 inventory. Write the flags out each time: zsh passes a variable that holds several as one argument.
- `--baseline-root <tmp_root>/<YYYY-MM-DD>_<HHMMSS>/templates/` — only when Step 2a scheduled on-the-fly template translations this run (`content_language` has no shipped `templates/project-skeleton.<lang>/` variant). The script's baseline-aware categories then compare against the tmp-translated tree instead of the canonical EN fallback. en/zh consumers ship their variant: omit the flag and the script uses its default plugin-tree resolver. A different baseline between invocations produces a spurious "post-fix drift remains" anomaly.

The script prints this JSON structure — the **interface contract**:

```json
{
  "plugin_root": "...", "target_root": "...",
  "baseline_root": "<path> | null",
  "consumer_content_lang": "en|zh|<ISO 639-1>",
  "agents_sync": {
    "skipped": false,
    "stale":   [{"name": "...", "source_path": "...", "source_type": "skill|asset", "target_path": "..."}],
    "missing": [/* same as stale; source_type="asset" items mirror non-SKILL.md skill assets */],
    "orphan":  [{"name": "...", "target_path": "..."}],
    "asset_orphan": [{"name": "...", "target_path": "..."}],
    "own":     ["<name>"]   // stale, but the project's own skill, no holo copy
  },
  "missing_template": [{"rel": "...", "source_path": "...", "target_path": "..."}],
  "missing_section":  [{"rel": "...", "header": "## ...", "source_path": "..."}],
  "missing_field":    [{"rel": "ai_context/skills_config.md",
                        "section": "## ...", "key": "...",
                        "form": "backticked|plain",
                        "source_path": "..."}],
  "gitignore_missing_lines": [{"rel": ".gitignore", "pattern": "...",
                              "source_path": "...", "target_path": "..."}],
  "claude_agents": {
    "present": true,
    "first_line_placeholder": false,
    "unexpected_diffs": [{"line": N, "CLAUDE": "...", "AGENTS": "..."}],
    "unexpected_diffs_truncated": 0
  },
  "claude_agents_lang_drift": [{"rel": "CLAUDE.md|AGENTS.md",
                                "axis": "content_language|conversation_language",
                                "expected": "<skills_config value>",
                                "actual": "<file value or null>"}],
  "missing_l1_directive": [{"rel": "commands/<name>.md|skills/<name>/SKILL.md", "reason": "..."}],
  "l1_directive_drift":   [{"rel": "commands/<name>.md|skills/<name>/SKILL.md", "missing_substrings": ["..."]}],
  "lang_mirror_drift":    [{"variant": "project-skeleton.<lang>", "rel": "...", "kind": "MISSING|ORPHAN"}],
  "legacy_skip_marker":   [{"rel": "ai_context/<...>.md", "line": N, "snippet": "..."}],
  "decisions_fat_format": [{"rel": "ai_context/decisions.md", "entry": N, "line": L, "nonempty_lines": K, "chars": C, "has_pointer": bool}],
  "sentinel_layout_drift": [{"rel": "...",
                             "sub_shape": "missing_sentinel | partial_sentinel | heading_drift | block_content_drift",
                             // common: "source_path"
                             // partial_sentinel: + "level": 1|2|null, "header": "...|null", "detail": "..."
                             // heading_drift:    + "level": 1|2, "header": "..."
                             // block_content_drift: + "section": "## ... | preamble", "block_index": N,
                             //                       "plugin_excerpt": "...", "consumer_excerpt": "...",
                             //                       "diff_summary": "..."
                             }]
}
```

**Categorize each finding into one of three buckets**:

1. **Conflict-triggering** (→ Step 5a smart-merge):
   - `sentinel_layout_drift`, any sub_shape (`missing_sentinel` / `partial_sentinel` / `heading_drift` / `block_content_drift`) — the dispatch is sub_shape-agnostic (`${plugin_root}/docs/architecture/smart-merge.md`).
   - File-body language mismatch is **not** in this bucket: Step 2b handled it, and this step runs on the post-Step-2b state. A mismatched file the user chose not to translate surfaces here only if its sentinel structure also drifted.
2. **Deterministic-fixable** (→ Step 5b `--fix`):
   - `agents_sync.stale` / `agents_sync.missing` / `agents_sync.asset_orphan` (`stale` / `missing` include `source_type="asset"` items — non-SKILL.md skill assets; `asset_orphan` = a mirror asset without a plugin source, deleted by `--fix`). `agents_sync.orphan` — a whole skill the plugin no longer ships, or the consumer's own skill under `.agents/skills/` — is **display-only**: `--fix` never deletes it and lists it in `fix_counts.orphan_kept` instead.
   - `missing_template` (markdown templates that were `NEW` are already copied by Step 3; what remains here is non-markdown templates or gaps only the script's check found — both go through `--fix`'s template copy).
   - `missing_section` (the script reports it only for files without `sentinel_layout_drift`; in a file that goes to smart-merge, the merge restores the section), `missing_field`, `gitignore_missing_lines`.
   - `claude_agents_lang_drift` — always standalone: the axis bullets live in gap territory outside the sentinel block, so the script's field-level `fix_claude_agents_lang_drift` sync handles every case.
3. **Display-only by design** (→ Step 5c, no ask, no execution):
   - `claude_agents.unexpected_diffs` (CLAUDE↔AGENTS asymmetric guidance; the script never auto-merges it — unlike the §Language bullet sync above).
   - `lang_mirror_drift` (variant template directory parity; an auto-fix would delete legitimate translations or copy English into a translated variant. The maintainer reconciles through a translation pass — the Step 2a chain or a dedicated `/full-review` round).
   - `legacy_skip_marker` (outside `--fix` scope).
   - `decisions_fat_format` (entries in `ai_context/decisions.md` not in the two-tier index form — old single-file entries, or entries whose statement grew back past the 200-character ceiling. Moving the full text into `docs/decisions.md` and distilling the index line is LLM semantic work owned by `/compress-ai-context`'s format-migration step).
   - `missing_l1_directive` / `l1_directive_drift` (skill-body prose; fixed via `/go` on the affected skill body).

Build `<conflict_files>` = the set of file paths in bucket 1.

**Short-circuit**: strictly `len(<conflict_files>) == 0` AND bucket 2 = ∅ AND bucket 3 = ∅ → Step 5 is skipped and Step 6 returns with all counters zero. Display-only findings count as non-empty for this gate: when only bucket 3 has findings, Steps 5a / 5b are skipped but Step 5c still runs, because its findings must reach `remaining_drift` and the caller's final print (a consumer whose only finding is `decisions_fat_format` must get the migration offer, never a bare "✅ in sync").

### Reconcile.Step 5 — 3-bucket dispatch (Step 5b runs first, then Step 5a; sequential)

> **Language**: Steps 2–3 wrote `content_language` files and the script output is English. The bucket-3 print and the asks below are user-facing → `conversation_language`; category keys and file paths stay verbatim.

**Compose the batched ask** (max 4 questions per `<ask tool>` call; both questions fit):

- **Q-conflict** (only when `len(<conflict_files>) ≥ 1`) — the Layer 1 aggregate ask of `${plugin_root}/docs/architecture/smart-merge.md`. One question, 4 options:
  1. Smart-merge all — dispatch the 4-sub-agent chain for each file in `<conflict_files>`.
  2. Overwrite all with new plugin version — snapshot, then overwrite each file with the resolved new plugin template content.
  3. Keep all existing files (skip merge) — leave each conflict file as-is; sections the new template added stay missing.
  4. Per-file confirmation → Layer 2 ask per file (4 options each: smart-merge / overwrite with new plugin / keep (no merge) / skip current file). When `len(<conflict_files>) > 3` the Layer 2 fan-out emits `ceil(N/4)` `<ask tool>` batches.
- **Q-fixable** (only when bucket 2 ≠ ∅) — `Auto-fix all` / `Skip all` for the deterministic-fixable findings, with categories + counts shown inline. Name each skill in `agents_sync.own` (the project's own; holo's of that name replaces it) and each `asset_orphan` file (deleted); both are copied to a snapshot first.

Send Q-conflict + Q-fixable in **one batched `<ask tool>` call**. Bucket-3 findings are printed inline above the ask block — there is no question for them.

**Execution order — Step 5b first, then Step 5a, sequential, never concurrent.** Both can write the same consumer file: a `CLAUDE.md` may carry a gap-territory `claude_agents_lang_drift` (5b) and a sentinel-block `sentinel_layout_drift` (5a), and concurrent writes would let the last writer win. With 5b first, the smart-merge merger sees the post-5b file — axis bullets synced, mirror populated — and decides Covered-vs-Preserve on clean structural ground; its writes then layer on top, because it touches only sentinel-bracketed content and extracted preserve fragments, never the gap-territory bullets 5b just fixed.

**Step 5b — deterministic `--fix`** (executes the Q-fixable answer):

- `Auto-fix all` → invoke, with the Step 4 `<flags>`:
  ```bash
  python3 "${plugin_root}/scripts/holo_update_check.py" --target <target_root> --plugin-root <plugin_root> --fix --json <flags>
  ```
  The script checks first, then fixes. It prints the findings object of Step 4 as it stood *before* the fix, plus one top-level key, `fix_counts`, returned verbatim in Step 6.

  **Post-fix self-check**: invoke `--json` once more, without `--fix`, with the same `<flags>`. Rule: every bucket-2 category is empty after `--fix` — `agents_sync.stale` / `missing` / `asset_orphan`, `missing_template`, `missing_section`, `missing_field`, `gitignore_missing_lines`, `claude_agents_lang_drift`. Everything else may remain: bucket 1 (`sentinel_layout_drift`, resolved by Step 5a), bucket 3, and `agents_sync.orphan` (kept by design). One tolerated exception: `claude_agents_lang_drift` stays > 0 for a structurally pre-#17 §Language section where both axis bullets are absent — the script skips it, and the user re-runs `/holo:init` or upgrades the section by hand. Any other bucket-2 category still non-empty → record the anomaly in `remaining_drift` and stop the dispatch (a script bug or a permission problem).
- `Skip all`, or bucket 2 empty → no script invocation; `fix_counts` has every counter 0, empty lists and `snapshot_dir: null`.

Add each `fix_counts.orphan_kept` entry to `remaining_drift` so the caller's final print shows it.

**Step 5a — smart-merge dispatch** (executes the Q-conflict answer after Step 5b completes):

- Option 1 (Smart-merge all) → for each file in `<conflict_files>`, dispatch the 4 sub-agents per `${plugin_root}/docs/architecture/smart-merge.md` "4-sub-agent dispatch". Each brief carries: the paths of the consumer file (post-Step-5b state), the resolved new plugin template (from Step 2a) and the snapshot file; the sentinel marker rules from `${plugin_root}/docs/architecture/section-version-sentinel.md`; the smart-merge logic from `${plugin_root}/docs/architecture/smart-merge.md` (trigger condition / three-layer ask / Layer 3 orphan-content fallback / edge cases / Covered vs Preserve); the target `content_language`; and it ends with the dispatch line at the top of `## Reconcile core`. Agent 1 (merger + translator) returns the merged output to a staging path under `<tmp_root>`; Agents 2 / 3 / 4 verify (Agent 4 only when translation happened). Fix-loop = one Agent 1 retry on FAIL; a second FAIL surfaces the staging output + outstanding findings with the 3-option user ask of smart-merge.md "Failure surface".
- Option 2 (Overwrite all) → snapshot first, then write each file with the resolved plugin template content.
- Option 3 (Keep all) → no action.
- Option 4 (Per-file) → Layer 2 ask, then per file: option 1 = smart-merge this file; option 2 = overwrite this file; options 3 / 4 leave it unchanged.

**Snapshot before any disk write**: for Layer 1 options 1 and 2 and Layer 2 options 1 and 2, run `take_snapshot(target_root, slug="holo-reconcile-smart-merge", file_paths=<conflict_files>)` first (Layer 2: the files picked for merge or overwrite).

**Special case — non-target-language consumer file reaches Step 5a**: this arises only when the user picked `No` at Step 2b (the Yes path translated every mismatched file). A consumer file in a non-target language whose sentinel structure also drifted then enters `<conflict_files>`. Agent 1 receives the wrong-language file and, per `${plugin_root}/docs/architecture/smart-merge.md` §Edge cases §Covered vs Preserve translation interaction, translates the extracted preserve fragments on the way to the merged output; Agent 4 reviews each `translation_log` entry. The translation is scoped to the user-content fragments that need it — whole file bodies are never translated here.

**Step 5c — display-only**:

No ask, no execution. Append every bucket-3 finding to `remaining_drift` with its category + per-finding detail so the caller's final print can show the count + list. For `decisions_fat_format` findings, additionally set `migration_pending = { count: N }` in the Step 6 return — the caller turns it into an ask-gated `/compress-ai-context` chain (`/holo:update` Step 3.5 / `/holo:init` Step 7.5).

### Reconcile.Step 6 — Return

Build the structured return value — this block is its single definition; callers refer to it:

```
{
  write_counts: {
    merged:               <Step 5a Option 1/4 success count>,
    overwritten:          <Step 5a Option 2/4 success count>,
    kept:                 <Step 5a Option 3/4 file count>,
    failed:               <Step 5a Option 1/4 retry-still-FAIL count>,
    new_copied:           <Step 3 count>,
    deterministic_fixed:  <sum of the eight integer counters in fix_counts>
  },
  fix_counts: {                       # the `fix_counts` key of Step 5b's `--fix --json` output, verbatim
    regenerated, created, deleted,    # eight counters; these three: the .agents/skills/ mirror
    template_copied, section_appended, field_appended, gitignore_appended, claude_agents_lang_fixed,
    own_replaced: [...],              # names: the project's own skills that holo's replaced
    snapshot_dir: "<path or null>",   # where --fix copied those and the deleted files
    orphan_kept: [...]                # skill-level orphans left in place: [{name, target_path}]
  },
  snapshot_dirs: [...],               # every take_snapshot() of this run: Step 2b, Step 5b (fix_counts), Step 5a
  remaining_drift: [...],             # bucket 3 + what the user skipped of buckets 1 and 2 + orphan_kept + Step 5b post-fix anomalies
  migration_pending: false | { count: N },  # set by Step 5c when decisions_fat_format findings exist; consumed by the caller's migration offer (/holo:update Step 3.5, /holo:init Step 7.5)
  translation_log: [...]              # all Step 2 work items (success + failure)
}
```

## Constraints

- After changing a finding category or a JSON shape in `scripts/holo_update_check.py`, sync the Reconcile.Step 4 contract block in this file and every other file that enumerates the categories.
- To change how a file is landed, edit `## Reconcile core` above; do not copy its logic into the `/holo:init` shell.
