# Smart-Merge — Conflict-Resolution Protocol invoked from the Reconcile core

> **Read from an installed plugin?** This doc ships with the plugin.
> Plugin-root paths: `commands/`, `scripts/`, `templates/` and the two
> shipped docs `docs/architecture/smart-merge.md` /
> `section-version-sentinel.md`. Consumer-project paths:
> `ai_context/*.md`, `CLAUDE.md`, `AGENTS.md`, `logs/file_snapshots/`.
> Development-only, not shipped: `decisions.md` entry numbers, `T-…`
> task IDs, `logs/change_logs/` and every other `docs/` file (e.g.
> `drift-detection.md`) — provenance only, not needed to apply the
> rules below.

Plugin-template files on the consumer side often diverge from the
plugin's canonical version: the user filled placeholders, added their
own sections, translated the file, or the plugin upgraded since the
last init. Smart-merge is the unified protocol invoked by the
**Reconcile core** in `commands/update.md ## Reconcile core` (called
by `/holo:update` Step 2 with mode = `"update"` and by `/holo:init`
Step 4 with mode = `"init-post-bootstrap"`) to land that divergence:
**take the new plugin template as structural authority, preserve user
content from the existing file, ask the user only when the merge
cannot decide on its own.**

This document is the single source of truth for the smart-merge
protocol body. The dispatcher lives in **one place** — the Reconcile
core — so both init and update flow through the same per-file landing
logic. `commands/update.md`'s Reconcile core carries a short
integration block that points here for the SOP body; no duplication,
no drift between init / update behavior.

> **Rationale and provenance**: the underlying design principles this
> SOP enforces live in `ai_context/decisions.md` §Skill Implementation
> #18 — the **extract-and-reformat principle** (new plugin template is
> the layout authority; user content is extracted from the old
> consumer file and refilled into the new sentinel structure), the
> **hard constraint** prohibiting mechanical marker-injection
> substitutes (any "plugin wins, snapshot for recovery" auto-fix that
> overwrites consumer block bodies loses user-added content), and the
> **T-SENTINEL-DRIFT-UNIFICATION** sub-bullet (Phase 1 unified
> `sentinel_layout_drift_check` + Phase 2 Agent 1 Covered-vs-Preserve
> decision + Agent 2 semantic-unit verification + Phase 3 cross-file
> rename). Read #18 first if you want the *why* behind any rule in
> this doc; this doc is the *how*.

> **Implementation status**: Phase 2 of [[T-INIT-UPDATE-SMART-MERGE]]
> (the simplified successor to [[T-UNIFIED-CONFORMANCE-DETECTION]],
> which was abandoned 2026-05-21 for over-engineering). Phase 1
> shipped the contract / cross-file alignment layer in commit
> `556dac4`; phase 2 lands this doc + init / update integration.
> Trigger 2 (file-body language mismatch) retired by
> [[T-RECONCILE-CORE-UNIFY]] 2026-05-22 — `commands/update.md`'s new
> `## Reconcile core` Step 2b owns file-body translation; smart-merge
> dispatch is now sentinel-aware-drift-only and is invoked by the
> Reconcile core (not by `/holo:init` Step 3 or `/holo:update` Step 3
> directly).

## Trigger conditions

A consumer file enters smart-merge **only** when this fires:

1. **Sentinel-aware drift** — `scripts/holo_update_check.py` emits a
   `sentinel_layout_drift` finding for this file. The unified
   detector surfaces 4 sub_shapes (informational triage labels; all
   route to smart-merge regardless): `missing_sentinel` (consumer
   has zero markers while plugin template has markers),
   `partial_sentinel` (consumer is missing markers / sentinel blocks
   the plugin has), `heading_drift` (consumer-orphan marker-bearing
   H1 / H2 not in plugin), `block_content_drift` (plugin canonical
   block body differs from consumer's at the same sentinel
   position). Smart-merge dispatch is sub_shape-agnostic — the
   merger reads the consumer file end-to-end, the sub_shape only
   helps the user understand what changed in the printed report.

If the trigger does not fire for a file, the file is in-sync and
smart-merge does nothing (per requirement: "没冲突就不动").

**File-body language mismatch is NOT a smart-merge trigger** (changed
2026-05-22 with `T-RECONCILE-CORE-UNIFY`). Consumer-file language
mismatch against the user's target `content_language` is handled by
**Reconcile.Step 2b preprocessing** (in `commands/update.md ## Reconcile
core`): a CJK heuristic pass per consumer file → mismatched files go
into a `mismatch_list` → one user ask → on `Yes`, the existing 4-agent
in-place translation chain (Semantic / Glossary / Structure /
Back-translation, all-must-pass) translates each file before the
sentinel-aware drift detection runs. **On the Yes path** translation
happens before smart-merge sees the file, so by the time smart-merge
dispatches every consumer file is already in `content_language`. **On
the No path** (user declined translation) a consumer file in a
non-target language whose sentinel structure also drifted may still
enter smart-merge dispatch; in that case Agent 1's existing preserve-
content translation chain handles the user fragments (see §Covered vs
Preserve translation interaction in Edge cases + `commands/update.md`
Reconcile.Step 5a "Special case — non-target-language consumer file
reaches Step 5a"). The smart-merge merger's translation responsibility
is now limited to **extracted preserve content only** — never whole
file bodies. Rationale: the file-body translation path used by the
retired trigger was less rigorous than the 4-agent in-place chain
(Agent 1 alone vs all-four-must-pass), and routing the same logical
operation through two different mechanisms made the file-update
protocol harder to audit.

**`claude_agents_lang_drift` is NOT a smart-merge trigger.** Since
`ai_context/decisions.md §Language Configuration #17` Layout footer
(2026-05-22), the two `content_language` / `conversation_language`
backticked-bullet axis values live in gap territory outside
`<!-- holo:section start/end -->` blocks in CLAUDE.md / AGENTS.md, so
the bullets cannot participate in `sentinel_layout_drift` on the same
lines. `claude_agents_lang_drift` is thus structurally always a
standalone alignment finding — handled by the deterministic
`fix_claude_agents_lang_drift` auto-fix in `holo_update_check.py`
(field-level bullet rewrite: skills_config → CLAUDE/AGENTS sync,
Source-of-truth model A unchanged). Smart-merge never invokes for
`claude_agents_lang_drift`. The historical condition (3) "§Language
hardcoded-value drift co-existing with another trigger on the same
file" was retired by this layout change; the file-body language
mismatch trigger (2) was retired separately by
T-RECONCILE-CORE-UNIFY — see the §File-body language mismatch
paragraph above.

## Template source resolution

Smart-merge always feeds the merger sub-agent a **template source**
in the **user's target `content_language`**. **Resolving** which
filesystem path serves as that template source is the
**Reconcile core's** responsibility (specifically Reconcile.Step 2a in
`commands/update.md ## Reconcile core`), not smart-merge's. Smart-
merge only requires: "tell me the template root path, and the file
inside it that corresponds to the consumer file we're merging."

The resolution chain (single source for both callers, since both go
through the Reconcile core):

- **Reconcile.Step 2a** resolves the source per template file: prefer
  `${CLAUDE_PLUGIN_ROOT}/templates/project-skeleton.<content_language>/`
  variant when present (e.g. `.zh/`); fall back to canonical
  `${CLAUDE_PLUGIN_ROOT}/templates/project-skeleton/` (English); when
  neither matches the target language, run the on-the-fly 4-agent
  translation chain (Semantic / Glossary / Structure /
  Back-translation, all-must-pass) en → `${content_language}` and
  write the translated output to:

  ```
  <tmp_root>/<YYYY-MM-DD>_<HHMMSS>/templates/...
  ```

  where `<tmp_root>` is **project-configurable** via
  `ai_context/skills_config.md ## Tmp directory` (single gap-territory
  bullet `Smart-merge tmp root: <path>`; default `./tmp/holo/`).
  Resolution rule: the bullet value is joined with `target_root`
  (repo root, NOT the CWD of skill invocation — `/holo:update` may
  run from a subdirectory). Section absent or bullet value `(none)` →
  graceful fallback to `${TMPDIR:-/tmp}/holo-tmp-<YYYY-MM-DD>_<HHMMSS>/`
  with a one-line warning print (top-of-file rule in `skills_config.md`).
  Every `<YYYY-MM-DD>_<HHMMSS>` stamp in these tmp paths is UTC — the
  clock `take_snapshot` uses — not the project's `## Timezone` clock,
  so one run's staging and snapshot directories line up.
  The plugin directory is read-only and must not be modified. The tmp
  path persists until the calling skill exits (commit landed or user
  exit); cleanup is left to the OS so the user can inspect translated
  templates if smart-merge surfaces anything for review.

Every plugin file in the Step 1 inventory thus carries a
`resolved-template-path` in the user's target language by the time
Reconcile.Step 5a dispatches smart-merge.

Distinct from `## File snapshots` (persistent user-restorable backups
under `<snapshot_root>` — default `logs/file_snapshots/`, configurable
per `ai_context/skills_config.md ## File snapshots`): snapshots are
committed under the repo's log tree; tmp is OS-cleanup transient
working space (graceful even if cleared mid-run, since smart-merge
re-stages on the next invocation).

The 4-agent translation chain itself is **out of scope for this doc**
— it is shared infrastructure documented in
`commands/update.md ## Reconcile core` Step 2 (Semantic fidelity /
Glossary / Structure-fence / Back-translation, all-must-pass).
Smart-merge only consumes the resolved template root; it does not
orchestrate the translation.

## Three-layer ask

When ≥ 1 file enters smart-merge, the command **aggregates** all
conflicting files and asks the user **once** at Layer 1. Layer 2 and
Layer 3 are nested escalations.

### Layer 1 — aggregate across all conflicting files (4 options)

Ask once — 4 options is also the per-question maximum of Claude Code's
`AskUserQuestion`. Question wording (translated to
`conversation_language`):

> "检测到 `<N>` 个文件存在冲突: `<file1>`, `<file2>`, ... 怎么处理？"

1. **全部智能合并** — every conflicting file runs the 4-sub-agent
   smart-merge dispatch (default recommended).
2. **全部用新 plugin 覆盖** — every conflicting file gets overwritten
   by the new plugin template (after `take_snapshot` backup).
3. **全部保留现有文件不合并** — leave every conflicting file as-is on
   disk; no merge, no overwrite — sections the new template added stay
   missing. This is also the skip path:
   `/holo:init` continues with later steps, `/holo:update` returns to
   final print. (`claude_agents_lang_drift` is always handled
   independently by the lightweight `fix_claude_agents_lang_drift`
   path — it is not a smart-merge trigger, so this option does not
   affect §Language bullet sync.)
4. **逐文件确认** → drop into Layer 2 for each file.

### Layer 2 — per-file (4 options, asked once per conflicting file)

For each file (only fires when Layer 1 = option 4):

> "文件 `<rel>` 冲突类型: `<list of triggers>`. 怎么处理？"

1. **智能合并** — run the 4-sub-agent smart-merge dispatch for this
   file.
2. **用新 plugin 覆盖** — overwrite with new plugin template (after
   `take_snapshot` backup).
3. **保留不合并** — leave this file as-is.
4. **跳过当前文件** — same as 3 for the file's smart-merge body; if
   the user later reruns `/holo:update`, the file will re-trigger.
   (Functional equivalent of "保留不合并" — both options exist for
   semantic clarity; "skip" is the gentler intent label.)

### Layer 3 — orphan user content placement (4 options)

Fires **inside** the 4-sub-agent dispatch (Agent 1's merger pass) when
the merger encounters a piece of user content from the consumer file
that has **no obvious destination** in the new plugin template (e.g.
the plugin removed a `## X` section in the new version, and the
consumer had filled-in user content under `## X`; or a consumer-added
user H1 / H2 section whose title doesn't match any new plugin
section).

Before asking the user, the merger sub-agent attempts an LLM
classification: "can this content be reasonably absorbed into one of
the new plugin sections?" If yes (with high confidence) → place it
there silently, surface the placement in the post-merge summary. If
no, ask:

> "用户内容 `<3-line excerpt>` (来自源文件 `## <heading>` 段) 在新模板中没有对应 section. 怎么处理？"

1. **保留原 section heading + 用户内容** — keep the original consumer
   heading as a new H2 inserted at the same relative position in the
   output; **does not get a `<!-- holo:heading -->` marker** (user
   territory, not plugin-owned).
2. **保留用户内容 + 用户指定 heading** — sub-prompt asks the user
   for a new heading title; merger inserts that as a new H2 in the
   output; **does not get a marker**.
3. **删除用户内容** — drop the content. (Backup file still has it via
   `take_snapshot`, so this is reversible by editing back from the
   snapshot.)
4. **跳过这段用户内容的处理** — keep the content in the output but
   **at its original relative position in the consumer file**,
   without forcing a heading match. The merger emits it as a free
   block in user-territory gap (no marker). Equivalent to "save it as
   placed-in-place, don't try to find a home for it."

## 4-sub-agent dispatch

When a file is approved for smart-merge (Layer 1 option 1 or 2, or
Layer 2 option 1), the command **dispatches 4 sub-agents in parallel**
(modeled on `/holo:full-review`'s pattern). Sub-agent contracts:

### Agent 1 — merger + translator

**Input** (parent-provided prompt body):
- Path to consumer file (existing on-disk file with user content)
- Path to new plugin template file (from
  `${CLAUDE_PLUGIN_ROOT}/templates/project-skeleton/...` or the tmp
  translated tree if pre-translation ran)
- Path to backup snapshot file (already created by
  `take_snapshot` before dispatch)
- Sentinel rules: `<!-- holo:heading -->` markers on H1 + H2 mark
  plugin-owned headings; `<!-- holo:section start --> ... <!-- holo:section end -->`
  brackets mark plugin canonical body blocks; everything else is
  user-territory (preserve verbatim)
- Smart-merge logic injection (this doc's ## Trigger conditions /
  ## Three-layer ask Layer 3 / ## Edge cases sections, pasted
  verbatim or referenced by file path)
- Target `content_language` (for translating extracted user content
  if the consumer file's content language differs)

**Output** (returned to parent):
- Merged file content (full markdown, written to a staging tmp path
  `<tmp_root>/<YYYY-MM-DD>_<HHMMSS>/merge/<rel>`, sharing the same
  `<tmp_root>` resolved in §Template source resolution)
- A structured report:
  - `placements`: list of "user content from `<src section>` →
    `<dst section>`" entries (silently auto-placed by merger; surface
    to user as post-merge summary)
  - `orphans_asked`: list of Layer 3 ask events (with user's choice)
  - `translation_log`: list of "extracted user content originally in
    `<src lang>`, translated to `<target lang>`" entries

**Behavior**:
- Use new plugin template as **layout authority**: marker placement,
  heading text on marker-bearing H1 / H2, section ordering, and the
  shape of each sentinel block come from the new template. Per-piece
  block-body decisions go through the **Covered vs Preserve decision**
  sub-section below (not all "canonical block content" should be
  taken verbatim — user-customized values that happen to live inside
  sentinel blocks must survive).
- Extract user content from consumer file's user-territory gaps +
  user-added sections; place into the new template's corresponding
  positions (same heading match → drop in; orphan → Layer 3 ask;
  inline `<...>` placeholder filled value → substitute into new
  template's placeholder location, even if the placeholder moved).
- When uncertain whether a piece of user content should be kept,
  **keep it** (Layer 3 option 4 fallback). This rule extends into
  the Covered vs Preserve decision below: when uncertain about
  classification, fall to preserve.
- If translation is needed (consumer file content lang ≠ target
  lang), translate **extracted preserve content only** (not the
  template — template is already in target lang via pre-translation
  sub-flow; covered content rides on the template's translation).
  See §Covered vs Preserve translation interaction in Edge cases for
  the full interaction with Agent 4.

#### Covered vs Preserve decision

For **each piece of consumer content that lives inside a sentinel
block** (i.e. the kind of content the old "every plugin canonical
block ... verbatim" rule would have silently overwritten), Agent 1
classifies into one of two categories and routes accordingly:

- **Covered** — the piece is a generic operating rule / compactness
  directive / structural prose that the plugin canonical block is
  *meant* to define authoritatively. Take the plugin canonical block
  for this piece (drop the consumer's wording). The consumer's prior
  wording is semantically subsumed by the new template's wording and
  is not lost information.

  Concrete examples (non-exhaustive):
  - the Compactness Requirements bullets (rule 5 of the MAINTENANCE
    block atop `ai_context/conventions.md`) —
    generic "shorter is better" / "≤ 5 lines per entry" operating
    rules that the plugin enforces.
  - `ai_context/skills_config.md` §Language section's *description*
    paragraphs (the prose explaining `content_language` /
    `conversation_language` axes), the §Timezone *fallback* clause,
    the top-of-file fail-loud rules.
  - PRE / POST / REVIEW change-log section names + `Status` tokens
    (`## Background / Trigger` / `## Conclusion and decisions` /
    `Status: PRE` etc.) — protocol structural prose.
  - Generic methodology blockquotes (`/go` step bodies that
    happened to leak into consumer copies; sentinel headings
    describing the dual-marker mechanism).

- **Preserve** — the piece is project-specific data / customized
  values / user-added decisions / observations whose loss would
  destroy information the user authored. Extract the piece from the
  consumer file and place it back into the new template's
  corresponding position (gap territory adjacent to the sentinel
  block, OR another sentinel block if the new template restructured
  the section). Translation runs via Agent 1 + Agent 4 chain if the
  extracted content's language differs from the target.

  Concrete examples (non-exhaustive):
  - `ai_context/skills_config.md` `## Background processes` /
    `## Source directories` / `## Activity sources` bullet *values*
    (the project's actual pgrep patterns, source dirs, change-log
    path overrides — even when these bullets live structurally
    adjacent to template prose).
  - Project name (`<project-name>` substituted at init time), main
    branch name, timezone command override, language code values.
  - `ai_context/decisions.md` / `ai_context/handoff.md` body content
    — user-authored project state.
  - User-added bullets inside §Cross-File Alignment table rows
    (project-specific lockstep pairs); user-extended §Language
    Notes; user comments inside `<!-- holo:section -->` blocks
    that record a project-specific deviation.

**Conservative default** (non-negotiable): when the classification is
*uncertain* — i.e. the piece could plausibly be either covered or
preserve — fall to **preserve**. The cost of preserving covered
content is at most cosmetic redundancy (the merged output may carry
both the new canonical wording and the consumer's prior wording in
adjacent gaps); the cost of mis-classifying preserve content as
covered is *information loss*. This asymmetry forces the default to
preserve. The conservative default mirrors the existing "keep it" rule
in the §Behavior bullet list above (Layer 3 option 4 fallback) — the
two rules are the same principle, applied to different surfaces
(Layer 3 = orphan placement; here = block-body classification).

**Zero-sentinel-consumer special case**: when the consumer file has
*no sentinel markers at all* (the `sentinel_layout_drift` sub_shape
`missing_sentinel` case), treat the **entire consumer file** as
user-territory. The merger takes the new plugin template's full
sentinel structure (markers, canonical blocks, layout) and **adds
sentinel boundaries around the merged output** from scratch. Each
piece of consumer content is then classified covered-vs-preserve
against the new template's canonical blocks; consumer content that
the new template subsumes is dropped (covered), consumer content
that the new template does not address is preserved in gap territory
adjacent to the most semantically related section. The conservative
default still applies — when uncertain, preserve.

### Agent 2 — fidelity reviewer

**Input**:
- Path to consumer file (source)
- Path to merged output file (Agent 1 staging output)
- Path to backup snapshot file
- Smart-merge logic injection (same as Agent 1)

**Output**:
- `verdict`: `PASS` | `FAIL`
- `findings`: list of "user content `<excerpt>` from `<src>` not
  found in output" or "user content placed in `<dst>` but loses
  context vs `<src>`" entries

**Behavior**:
- Walk consumer file by **semantic unit** (a bullet, a paragraph, a
  table row, a numbered-list item, a quoted block — not raw byte
  ranges or string-equality fragments). For each consumer semantic
  unit, locate the corresponding piece in the merged output.
- **For preserve units**: the unit must appear in the output with
  wording verbatim (smart-merge preserves user wording, only
  reorganizes placement). Flag any loss, paraphrasing, or contextual
  orphaning (e.g. content placed under wrong heading).
- **For covered-dropped units** (Agent 1 dropped the consumer's
  wording in favor of plugin canonical block wording per the Covered
  vs Preserve decision): the reviewer must **affirmatively confirm**
  that the corresponding plugin canonical block in the output
  semantically subsumes the dropped consumer unit. "Semantically
  subsumes" means: every concrete claim, constraint, or invariant
  the consumer unit made is also expressed (in possibly different
  wording) by the plugin canonical block. If subsumption is
  uncertain → FAIL (forces Agent 1 retry; per the conservative
  default the unit should have been preserved, not covered).
- String-equality match is insufficient: a covered unit will *not*
  string-match (Agent 1 dropped the consumer wording on purpose) and
  yet still survive semantically. Conversely, a preserve unit
  paraphrased by mistake will string-match poorly and must FAIL even
  though "the gist" is in the output.

### Agent 3 — format + sentinel reviewer

**Input**:
- Path to new plugin template file
- Path to merged output file
- Sentinel rules injection (same as Agent 1)

**Output**:
- `verdict`: `PASS` | `FAIL`
- `findings`: list of "missing `<!-- holo:heading -->` on H2
  `<heading>`" / "plugin canonical block at section `<heading>`
  differs from template" / "user-territory marker (PROGRESSIVE /
  standalone `<...>`) found inside sentinel block" etc.

**Behavior**:
- Verify the merged output respects all sentinel marker rules:
  - Every plugin canonical heading (from template) carries its
    `<!-- holo:heading -->` marker.
  - Every plugin canonical block body (between
    `<!-- holo:section start -->` and `<!-- holo:section end -->`)
    matches the template byte-for-byte (allowing minor whitespace
    normalization).
  - User-territory markers (PROGRESSIVE
    `_(none yet — delete this marker once content is added)_` /
    standalone-line `<...>` placeholders) live in gap territory,
    not inside sentinel blocks.
- Verify markdown structure parses (fenced code blocks balanced,
  no broken tables, etc.).

### Agent 4 — translation reviewer (conditional)

Fires only when Agent 1 reported `translation_log` entries (i.e. the
merger translated extracted user content). If no translation
happened in this file's merge, Agent 4 is skipped.

**Input**:
- Path to consumer file (source, in original lang)
- Path to merged output file
- `translation_log` from Agent 1
- Target `content_language`

**Output**:
- `verdict`: `PASS` | `FAIL`
- `findings`: list of "translation `<src text>` → `<dst text>` loses
  meaning" / "translated user term `<X>` conflicts with glossary
  canonical `<Y>`" entries

**Behavior**:
- For each `translation_log` entry, back-translate the merged output
  text and diff against the consumer source. Flag semantic drift.
- Reuse `${CLAUDE_PLUGIN_ROOT}/scripts/translation_glossary.md` for
  glossary consistency check.

### Parallel dispatch + fix-loop

The parent (Reconcile.Step 5a in `commands/update.md ## Reconcile
core`) dispatches all 4 (or 3 if Agent 4 is skipped) sub-agents in a
**single sub-agent batch** (parallel for runtimes that support it;
sequential fallback otherwise). Wait for **all verdicts** before
deciding.

- **All PASS** → write the merged output file to disk (overwriting
  consumer file), append the file to the post-merge summary.
- **Any FAIL** → re-dispatch Agent 1 with the failing sub-agents'
  findings injected as additional context ("the previous merge had
  these issues: ..."); collect the new staging output; re-dispatch
  Agent 2/3/4 to re-verify. **Maximum one retry**. If the retry's
  Agent 2/3/4 verdicts are still FAIL → **stop, do not write the
  output file, surface the merged staging output + outstanding
  findings to the user** with three options:
  1. **Land merged anyway** — write the staging output as-is, accept
     the findings.
  2. **Use new plugin template (overwrite)** — discard the staging
     output, overwrite consumer with new plugin template (snapshot
     is still safe).
  3. **Skip this file** — leave consumer file untouched.

## Backup

Before **any** smart-merge write to disk, the command runs:

```python
snapshot_dir = take_snapshot(
    target_root=<consumer_root>,
    slug="holo-reconcile-smart-merge",
    file_paths=<list of all conflicting files entering smart-merge>,
)
```

`take_snapshot` is the helper at `scripts/holo_update_check.py`
invoked from Reconcile.Step 5a (the smart-merge dispatch in
`commands/update.md ## Reconcile core`) before any disk write. It
writes to:

```
<snapshot_root>/<YYYY-MM-DD>_<HHMMSS>_holo-reconcile-smart-merge/<rel>
```

`<snapshot_root>` is resolved by the helper from
`ai_context/skills_config.md ## File snapshots` (default
`<consumer_root>/logs/file_snapshots/`; see
`docs/architecture/drift-detection.md` §File snapshot path resolution
for the full contract). The default `logs/` path is gitignored on
consumers; snapshots stay local. The slug identifies this round's run
for later inspection.

## Edge cases

### Post-deletion user content (plugin upgrade removed a section)

The plugin upgrade may delete a `## X` section that the consumer had
filled with user content. Agent 1's merger first attempts LLM
classification ("can this user content be absorbed into another
existing new plugin section?"). If yes (high confidence), place
silently + surface in post-merge summary as
`<src section ##X> → <dst section ##Y>`. If no, Layer 3 ask fires.

### Consumer-only sections (no marker)

Consumer-added sections that don't exist in the plugin template
(detected by absence of `<!-- holo:heading -->` marker on the
heading) are **preserved verbatim at their original relative
position** in the output. No marker is added (user territory). No
Layer 3 ask.

### Script-appended stub sections

One exception to the rule above: an unmarked `## X` whose whole body
is the `_(TODO — added by /holo:update; fill via /go or direct edit)_`
line, while the new template carries a marked `## X`, is a stub that
an earlier `--fix` appended. The template's `## X` section replaces
it; it is not preserved as consumer content. (The script no longer
appends such stubs to a file that has `sentinel_layout_drift`; this
rule cleans up stubs left by earlier runs.)

### Inline `<...>` placeholder-aware substitution

Plugin templates carry inline `<...>` placeholders embedded in
canonical prose (e.g. `# <project-name> — Claude Entry Point` in
CLAUDE.md). On init these get filled with user values (e.g.
`<project-name>` → `holo`). On a later upgrade, if the plugin moves
the placeholder to a different position or section
(e.g. `# <project-name> — Claude Entry Point` becomes
`# <project-name> Project (Claude)`), the merger:

1. Scans the new plugin template for all inline `<...>` placeholders +
   their lexical context.
2. Scans the consumer file for the same placeholders at their
   pre-upgrade positions, extracts the filled values.
3. Substitutes the filled values into the new template's placeholder
   positions (even if the position changed).

Standalone-line `<...>` placeholders (the whole line is `<...>`)
live in gap territory; they're handled by the regular user-content
extraction + placement (not this inline path).

### Translation glossary consistency

When Agent 1 translates extracted user content, glossary terms (from
`scripts/translation_glossary.md`) must use canonical translations.
Agent 4 verifies. If Agent 4 flags a glossary violation, fix-loop
re-runs Agent 1 with the canonical mapping injected.

### Covered vs Preserve translation interaction

Translation interacts with the Covered vs Preserve decision (Agent 1
sub-section) asymmetrically — only one side flows through the
translation chain:

- **Covered content** — taken from the new plugin template, which has
  already been resolved to the user's target `content_language` via
  the per-language variant chain (`templates/project-skeleton.<lang>/`
  → canonical `templates/project-skeleton/` → on-the-fly 4-agent
  translation; see §Template source resolution). Covered content is
  therefore **never re-translated** by Agent 1, and never appears in
  the merger's `translation_log`. Agent 4 (translation reviewer) does
  not see covered content — there is nothing to back-translate.
- **Preserve content** — extracted from the consumer file as-is, in
  the consumer's source language. When the consumer's source
  language differs from the target `content_language`, Agent 1
  translates the extracted preserve content and logs each translation
  in `translation_log` (per the existing §Behavior bullet). Agent 4
  back-translates each logged entry and flags semantic drift /
  glossary violations exactly as before — the existing chain handles
  preserve content unchanged.

**File-body translation is out of scope for Agent 1.** Whole-file
translation of consumer files in a non-target language is owned by
**Reconcile.Step 2b** in `commands/update.md ## Reconcile core` (per
T-RECONCILE-CORE-UNIFY): the 4-agent in-place translation chain runs
**before** sentinel-aware drift detection, so any consumer file Agent 1
sees has already been translated to the target `content_language`. The
`translation_log` is therefore guaranteed to contain only extracted
preserve fragments, never file-body rewrites.

Consequence for Agent 4 fire condition: Agent 4 still runs whenever
`translation_log` is non-empty (the existing rule). The
covered-vs-preserve refinement and the Reconcile.Step 2b carve-out do
not change Agent 4's trigger; together they clarify that the
`translation_log` only ever contains preserve content, never covered
content and never file bodies, so the reviewer's scope is naturally
bounded.

### Failure surface (post-retry FAIL)

After one retry and Agent 2/3/4 still FAIL, the command stops the
smart-merge for that file and surfaces (in chat):

```
File: <rel>
Smart-merge failed after retry. Outstanding findings:
  - [Agent 2] <finding>
  - [Agent 3] <finding>
  ...
Staging output preview (first 30 lines):
  <preview>

Options:
1. Land merged anyway
2. Use new plugin template (overwrite)
3. Skip this file
```

User picks; the command applies the choice and moves to the next
conflicting file. **No silent disk write on failure.**

## Collaboration interface (Reconcile core integration)

Smart-merge is dispatched **only** by the **Reconcile core** defined in
`commands/update.md ## Reconcile core` — both `/holo:update` (mode =
`"update"`) and `/holo:init` (mode = `"init-post-bootstrap"`) call into
the same Reconcile core, so this section describes one integration
point, not two.

Reconcile.Step 5a invokes smart-merge for every file the Step 4
drift-detection pass classifies as **conflict-triggering** (i.e.
carries a `sentinel_layout_drift` finding under any sub_shape). The
Layer 1 batched ask + per-file dispatch + 4-sub-agent chain + retry +
failure-surface flow runs exactly as described in the §Three-layer
ask and §4-sub-agent dispatch sections above. Reconcile.Step 5b
handles the deterministic-fixable bucket via
`scripts/holo_update_check.py --fix`, and Reconcile.Step 5c prints
the display-only bucket inline. **Execution order is sequential —
Step 5b runs first, then Step 5a** (per `docs/decisions.md`
§Skill Implementation #21 sub-decision 2; concurrent dispatch was
rejected because 5a and 5b can both write to the same consumer file,
e.g. a `CLAUDE.md` carrying both gap-territory
`claude_agents_lang_drift` and sentinel-block `sentinel_layout_drift`
findings — last-writer-wins under concurrency).

By the time a file reaches Reconcile.Step 5a, **Reconcile.Step 2 has
already** (a) resolved each plugin-template file to the user's target
`content_language` (Step 2a, per-language variant lookup with on-the-
fly 4-agent translation fallback), and (b) translated any
consumer-existing file whose detected language mismatches
`content_language` (Step 2b, in-place 4-agent translation). Smart-
merge never sees a file in the wrong language and never needs to
translate a whole file body — Agent 1's translation responsibility is
limited to extracted preserve fragments, as described in §Edge cases
§Covered vs Preserve translation interaction.

For markdown files, the **`merge` (mechanical append)** path that
existed pre-T-INIT-UPDATE-SMART-MERGE is removed; smart-merge replaces
it. For `.gitignore` files, reconciliation is deterministic
append-only union (no LLM) handled by Reconcile.Step 5b's `--fix`
invocation on `gitignore_missing_lines` findings — out of scope for
this doc, which covers `.md` files only. See `ai_context/decisions.md`
§Skill Implementation #14 for the `.gitignore` flow.

### Sentinel-aware finding consumer-language change

Phase 1 (commit `556dac4`) updated the labels on `heading_drift` /
`section_content_drift` / `claude_agents_lang_drift` from "report-only
by design" to "fix path = smart-merge ask flow per this doc". Phase 2
makes the labels accurate: `/holo:update` actually consumes these
findings to drive the smart-merge ask, instead of merely surfacing
them as display-only.

`total_drift()` accounting is **unchanged** — `sentinel_layout_drift`
(the unified detector that subsumed the historical `heading_drift` +
`section_content_drift` pair) stays excluded from the sum (per
`holo_update_check.py`'s existing NOTE comment), because its fix lands
via smart-merge ask flow rather than via the deterministic `run_fix`
path that `total_drift` tracks. `claude_agents_lang_drift` stays
counted in `total_drift` because the lightweight
`fix_claude_agents_lang_drift` path handles it deterministically
(post-2026-05-22 Layout footer the bullets live outside the sentinel
block so the finding is always standalone — no longer "when it
appears alone" but unconditionally).

## Out of scope

- **File-body language mismatch** — handled by Reconcile.Step 2b
  preprocessing in `commands/update.md ## Reconcile core`, not by
  smart-merge dispatch. See §Trigger conditions for the rationale.
- **Independent `scripts/smart_merge.py` script** — explicitly **not**
  built. SOP is doc-only; dispatch happens through the Reconcile core
  in `commands/update.md` (called by both `/holo:update` Step 2 and
  `/holo:init` Step 4). This is a design decision from the abandoned
  predecessor [[T-UNIFIED-CONFORMANCE-DETECTION]] (which proposed an
  extractor / merger / validator + ≤3-round fix-loop in a standalone
  Python script — over-engineering).
- **`.gitignore` reconciliation** — handled by Reconcile.Step 5b's
  deterministic `--fix` (append-only union, no LLM); this doc covers
  `.md` + other template-manifest files only. See
  `ai_context/decisions.md` §Skill Implementation #14 for the flow.
- **Plugin version persistence** — explicitly **not** tracked. The
  consumer side does not store "last update plugin version"; every
  `/holo:update` run compares against the current plugin and runs
  smart-merge on whatever it finds.
- **Sub-agent prompt detailed text** — sub-agent prompts are
  composed at dispatch time by the parent (Reconcile.Step 5a in
  `commands/update.md ## Reconcile core`), drawing the sentinel rules
  + smart-merge logic from this doc. No prompt template files under
  `prompts/` or `skills/` (avoiding another over-engineering trap from
  the predecessor todo).
