# Section Version Sentinel — plugin-owned vs user content marker

> **Read from an installed plugin?** This doc ships with the plugin.
> Plugin-root paths: `commands/`, `scripts/`, `templates/` and the two
> shipped docs `docs/architecture/smart-merge.md` /
> `section-version-sentinel.md`. Consumer-project paths:
> `ai_context/*.md`, `CLAUDE.md`, `AGENTS.md`, `logs/file_snapshots/`.
> Development-only, not shipped: `decisions.md` entry numbers, `T-…`
> task IDs, `logs/change_logs/` and every other `docs/` file (e.g.
> `drift-detection.md`) — provenance only, not needed to apply the
> rules below.

The sentinel mechanism is a pair of HTML-comment markers planted in
plugin template files that lets `/holo:init` and `/holo:update`
distinguish "plugin canonical content" from "user-added content" inside
the same consumer file. Two problems are solved by one mechanism:

1. **`/holo:update` section-content rewrite awareness.** When a plugin
   upgrade rewrites the body of a `## ` section without renaming the
   heading or adding new fields, the existing `holo_update_check.py`
   detection layer sees nothing (it checks heading presence + field
   presence, not body byte-equality). Full-content diff would flood
   with false positives because users legitimately customize the same
   sections.
2. **`/holo:init` smart-merge ownership disambiguation.** When the
   consumer already has a partially-customized `CLAUDE.md` /
   `ai_context/*.md` and `/holo:init` is re-run, the merger must decide
   which paragraphs to overwrite (plugin canonical) and which to
   preserve (user-added). With no marker, the merger can only guess.

Compressed pointer planned for [ai_context/architecture.md](../../ai_context/architecture.md)
§Key Boundaries — added in the phase that ships the runtime parser
(see "Phase map" below). Design-only Phase 1 leaves ai_context
pointers untouched.

Rationale entries in [docs/decisions.md](../decisions.md)
§Skill Implementation #18.

## Form

Two HTML-comment markers, neither nested:

### Heading marker (H1 + H2)

Every plugin canonical heading line — both the file's H1 (`# Title`)
and every H2 (`## Section`) — carries a trailing `<!-- holo:heading -->`:

```markdown
# Project Name <!-- holo:heading -->

## Session Start <!-- holo:heading -->
```

- Marker is on the same physical line as the heading, separated by
  one space.
- Renders invisible to markdown viewers (HTML comment).
- `grep -F 'holo:heading'` finds every plugin-owned heading.
- H1 and H2 share the same ownership semantics: marker present →
  plugin canonical (overwritten on upgrade with snapshot fallback).
  **Marker absence on a heading whose text matches a plugin
  marker-bearing heading is drift, not an opt-out** — the next
  `/holo:update` re-aligns sentinel structure via extract-and-reformat
  smart-merge (per `ai_context/decisions.md` §Skill Implementation
  #18; `docs/architecture/smart-merge.md`).

User-added sections (consumer-introduced `# …` or `## …` headings) do
NOT carry this marker — that is what tells the merger "this heading
is the user's, preserve it as-is".

### Section block marker

Plugin canonical body content within a section is wrapped in a paired
block marker:

```markdown
<!-- holo:section start -->
plugin owned content here
<!-- holo:section end -->
```

- `start` and `end` are independent HTML comments, NOT nested
  (markdown / HTML do not allow nested comments; two adjacent
  independent comments are valid).
- Block content can be multi-line markdown (paragraphs, lists, code
  fences, sub-headings deeper than H2).
- A single H2 section MAY contain multiple `start … end` blocks,
  interleaved with user content (see "Gap attribution" below).
- `grep -F 'holo:section start'` lists every plugin-owned block start.

### Preamble blocks (above H1 / between H1 and first H2)

Plugin canonical content that sits BEFORE the first H2 heading
splits into three regions:

1. **File-top HTML comment block** (typical: MAINTENANCE) — wrapped
   with three-adjacent-HTML-comments encoding (see subsection below).
2. **H1 heading line** itself — marker-bearing (`# Title <!-- holo:heading -->`),
   NOT wrapped in a sentinel block. H1 is its own ownership unit,
   parallel to H2.
3. **Intro paragraphs** between H1 and the first H2 — plugin canonical
   prose wrapped in a normal `<!-- holo:section start --> ... <!-- holo:section end -->`
   pair, just like an H2 section body.

#### MAINTENANCE block (special case: three adjacent HTML comments)

Plugin templates open with a `<!-- MAINTENANCE — read before … -->`
HTML comment. Wrapping this comment in another HTML comment would
create nesting (invalid). The sentinel encoding is three independent
adjacent comments:

```markdown
<!-- holo:section start -->
<!-- MAINTENANCE — read before editing this file.
1. …
2. …
… -->
<!-- holo:section end -->
```

All three render invisible. The MAINTENANCE comment's body text is
unchanged; only the surrounding bracketing comments are new. The
three-comment idiom is reserved for HTML-comment payloads; ordinary
plugin prose continues to use the standard `start … end` pair around
visible markdown.

## Match rules

Scanners parse a sentinel-aware file as a sequence of:

| Element | Detection regex (illustrative) | Attribution |
|---|---|---|
| Plugin H1 | `^# .* <!-- holo:heading -->\s*$` | Plugin canonical (sacred ground) |
| Plugin H2 | `^## .* <!-- holo:heading -->\s*$` | Plugin canonical (sacred ground) |
| User H1 / H2 | `^#{1,2} (?!.*<!-- holo:heading -->).*$` | User-added (preserve verbatim) |
| Section start | `^<!-- holo:section start -->\s*$` | Begins a plugin block |
| Section end | `^<!-- holo:section end -->\s*$` | Closes the open plugin block |
| Other line | (anything else) | User content (attribute to enclosing heading) |

The `holo:heading` marker is reserved for H1 + H2 lines. H3 / H4 /
etc. headings are never plugin-marked (they live INSIDE a section
block as part of the body content).

### Markdown-aware: skip fenced code blocks

Sentinel scanners MUST skip content inside fenced code blocks
(`` ``` `` or `` ~~~ `` pairs). Otherwise a section block that
illustrates the marker syntax in a code fence (e.g. a tutorial
section showing the literal `<!-- holo:section start -->` line)
would be mis-detected as a real block delimiter.

The scanner state is a 3-tuple: `(in_fence, fence_char, in_block)`.
Fence open / close toggles `in_fence`; while `in_fence` is true,
sentinel-marker regexes are not applied. Block open / close toggles
`in_block` only when `in_fence` is false.

### Gap attribution

A "gap" = lines that fall AFTER one `holo:section end` and BEFORE the
next `holo:section start` (or before the next `## ` heading, or
before EOF).

- Gap inside a section (between two blocks, or between a block and
  the next heading) → attributes to the enclosing `holo:heading`
  section as user content.
- Gap before any heading (preamble region) → attributes to file-level
  preamble as user content.
- Gap is preserved byte-for-byte; the merger never reformats user
  prose. Wording, indentation, and trailing whitespace are kept as
  the consumer wrote them.

## Edge cases

### User-territory marker placement (PROGRESSIVE + standalone `<...>`)

Two classes of plugin template markers signal "user fills this region
in" — they're invitations for the consumer to put content here:

1. **PROGRESSIVE marker**: `_(none yet — delete this marker once content is added)_` — typical for `ai_context/decisions.md` empty section, `ai_context/handoff.md §Next Steps` priority rows, `ai_context/handoff.md §What The User Cares About` bullet list, etc.
2. **REQUIRED `<placeholder>`**: a `<...>` token signaling "init Step 0 / Step 2 (Round 1) / Step 5 substitution fills a real value here" — typical for `<project-name>`, `<one or two sentences naming the primary goal>`, etc.

These markers MUST NOT live inside a `<!-- holo:section start/end -->`
block. The block is plugin sacred ground (overwritten on upgrade);
putting a user-territory marker inside it would corrupt the
substituted user value on every upgrade. Placement rule:

- **Standalone-line marker** (the entire line is the marker, with
  optional surrounding whitespace) → sits in a gap region between
  sentinel blocks. Bootstrap splits the section body around the
  marker line so prose-before-marker + prose-after-marker become two
  separate sentinel blocks (or zero blocks if no prose around).

  Example (`ai_context/decisions.md`):

  ```markdown
  ## Sections <!-- holo:heading -->

  <!-- holo:section start -->
  Pick stable thematic headers as the decision log grows...
  <!-- holo:section end -->

  _(none yet — delete this marker once content is added)_
  ```

  When the user replaces the marker with real content, the content
  sits in the gap (user-owned) and is preserved on upgrade. Plugin
  canonical prose above the marker is overwritten on upgrade as
  expected.

- **Multi-line standalone marker** (the marker text wraps across
  multiple lines but occupies the WHOLE body of its section — no
  surrounding canonical prose). Bootstrap detects this case
  conservatively (first non-blank line starts with `<` but not
  `<!`, last non-blank line ends with `>`, exactly one `<` and one
  `>` in the whole body, ≥ 2 non-blank lines) and emits the whole
  body as bare gap content, no sentinel wrapping. Parallel to the
  single-line case; same preservation semantics on upgrade.

  Example (`ai_context/architecture.md` Top-Level Structure):

  ```markdown
  ## Top-Level Structure <!-- holo:heading -->

  <bulleted list naming each top-level directory and what it holds in one
  line. New top-level directories get a row here.>
  ```

  When `/holo:init` Step 5.4 (Inferred fills, post-Reconcile)
  populates the placeholder with the actual directory tree
  (e.g. `- src/ — source code` bullets), the filled content replaces
  the placeholder in the gap region (user-owned) and is preserved
  on upgrade.

- **Inline marker** (a `<placeholder>` token embedded in a line that
  ALSO contains plugin canonical prose, e.g. `# <project-name> — Claude Entry Point`)
  → cannot be cleanly separated structurally; stays inside the
  containing element (the H1 line, with its heading marker; or a
  sentinel block, if inside section body). Inline placeholders are a
  documented constraint: substituted user values are NOT preserved
  by structural sentinel placement; preservation falls to the
  consumer of `scripts/sentinel_parse.py` — typically
  T-INIT-UPDATE-SMART-MERGE's extract-and-reformat smart-merge
  recognizes `<...>` patterns as substitution slots and refills user
  values when reformatting old consumer content into the new plugin
  template structure.

- **`<!` prefix is NOT a placeholder** — lines starting with `<!`
  (HTML comments like `<!-- maintainer guidance -->` or the
  MAINTENANCE block) are plugin canonical prose, not user-territory
  markers; they stay inside their containing sentinel block as
  normal block body.

### Heading add (plugin upgrade introduces a new `## X` section)

- New heading line + initial sentinel block come from the plugin
  template, inserted at the structurally correct position in the
  consumer file (between the same surrounding plugin headings as in
  the template).
- If a user heading already occupies the same position, the new
  plugin heading is inserted ABOVE the user heading (plugin order
  wins for plugin headings; user headings are pushed down without
  loss).

### Heading delete (plugin upgrade removes a `## X` section)

- The plugin heading line + every plugin block under it are removed.
- User content inside that section's gaps does NOT disappear — see
  "Post-deletion user-content fallback" below.

### Heading rename (plugin upgrade renames `## X` to `## Y`)

The deterministic detection script (`scripts/holo_update_check.py`)
surfaces rename candidates as a pair of orthogonal findings:
`sentinel_layout_drift` (sub_shape `heading_drift`, consumer has
marker-bearing `## X` that plugin no longer carries) +
`partial_sentinel` (plugin has new marked `## Y` that consumer doesn't
yet have). The script does NOT
classify these as rename — it cannot disambiguate (rename vs
deletion vs stale marker vs separate add) deterministically without
semantic judgement.

**Rename resolution is part of the extract-and-reformat smart-merge
in [T-INIT-UPDATE-SMART-MERGE]**, not in the
`scripts/holo_update_check.py` `--fix` path. The smart-merge takes
the new plugin template's heading list as the canonical structure,
extracts consumer's user content (including content under the
now-orphan `## X`), and refills it into the new `## Y` slot (or
wherever the semantic match lands). Old consumer's sentinel state
is irrelevant; the new plugin template's sentinel structure is
authoritative.

**User-localised rename of a plugin heading** (consumer renamed
`## Session Start` → `## 会话启动` while keeping the
`<!-- holo:heading -->` marker): smart-merge re-extracts user content
under the rename and refills into plugin v2's canonical heading.
The localised heading is lost on the next extract-and-reformat pass
because the marker declares plugin ownership. **Localizing
plugin-owned headings is not supported** — see §Out of scope.

### Block content overwrite

For every `holo:section start … end` block that exists in both
consumer and plugin v2:

- If byte-identical → no-op.
- If byte-different → overwrite consumer's block content with plugin
  v2's block content. Pre-overwrite snapshot of the consumer file is
  written to
  `<snapshot_root>/<YYYY-MM-DD>_<HHMMSS>_<slug>/<original-path>` for
  rollback (default `<snapshot_root>` = `logs/file_snapshots/`,
  configurable per `ai_context/skills_config.md ## File snapshots`;
  see "Snapshot" below).

If plugin v2 removed a block that consumer still has (block-delete
within a kept heading) → silently remove the consumer's block content
along with its `start` / `end` markers. User gap content adjacent to
the removed block is preserved.

### Post-deletion user-content fallback

When a plugin heading is deleted (plugin v2 no longer has the
`## X <!-- holo:heading -->` line), the user content in that
section's gaps must be relocated, not lost.

Resolution order:

1. **LLM auto-fold attempt.** Run an LLM pass with prompt: "Here is
   the gap content from deleted section `## X`. Here is the list of
   surviving plugin v2 headings + their intent summaries. Can this
   gap content be folded into one of them without semantic loss?
   Return either `target: <heading>` + the recomposed text, or
   `cannot_fold` with one sentence of why."
2. **Auto-folded outcome surfaces in the review report.** Every
   auto-fold is listed explicitly: `<deleted section> → <target
   section>` with the recomposed text shown. User can revert any
   single fold during the chat-side `apply / revert` step.
3. **Cannot-fold outcome → ask user three-way fallback.** The
   merger surfaces an `AskUserQuestion`:
   - **Keep as new user section** (default; create a new
     `## <X>` heading WITHOUT the `holo:heading` marker, content
     preserved verbatim)
   - **Merge into a specific heading** (user picks from the
     surviving heading list)
   - **Discard** (content lost; logged in the review report for
     audit trail)

The default is "Keep as new user section" precisely because the
contract is preserve-user-content-by-default; the user opts in to
merging or discarding.

### Consumer-only headings (no `holo:heading` marker)

Sections the user **added** (heading text never appears in the plugin
template's marker-bearing heading list — genuinely new H2 the plugin
doesn't know about) are preserved verbatim, position-stable, never
touched by the merger. Heading text, body content, and trailing
whitespace all stay as-written.

This is distinct from a consumer DELETING the marker on a heading the
plugin DOES know about: that case is partial-sentinel drift. The
script's `sentinel_layout_drift_check` surfaces the divergence via
sub_shape `partial_sentinel` (missing marker) + `heading_drift`
(consumer-orphan marker) + `block_content_drift` (body content
mismatch); the extract-and-reformat smart-merge re-aligns sentinel
structure on the next `/holo:update` per `ai_context/decisions.md`
§Skill Implementation #18.

### Detaching ownership

**Removed** — plugin guarantees structural completeness; no opt-out
path. Deleting `<!-- holo:heading -->` does not "detach" a section;
the next `/holo:update` re-aligns sentinel structure via
extract-and-reformat smart-merge (`docs/architecture/smart-merge.md`).
Consumers who want a permanently customized body fork the plugin
instead. Rationale: accidental marker deletion was indistinguishable
from intentional detachment (footgun); a single re-alignment path
removes the ambiguity.

## Snapshot

Every smart-merge / sentinel overwrite that touches a consumer file
takes a pre-write snapshot:

```
<snapshot_root>/<YYYY-MM-DD>_<HHMMSS>_<slug>/<original-path>
```

- `<snapshot_root>` = path resolved from
  `ai_context/skills_config.md ## File snapshots` (default
  `logs/file_snapshots/`; configurable per consumer project). Full
  resolver contract: `docs/architecture/drift-detection.md` §File
  snapshot path resolution.
- `<YYYY-MM-DD>_<HHMMSS>` = run time in UTC (`take_snapshot` stamps
  with `datetime.now(timezone.utc)`, not the `## Timezone` clock).
- `<slug>` = the caller's run identifier (e.g.
  `holo-reconcile-smart-merge`).
- `<original-path>` mirrors the consumer-relative path (e.g.
  `CLAUDE.md`, `ai_context/decisions.md`).

Snapshots are write-once for the run; the consumer can copy a file
back to undo a bad merge. No automatic rotation — `logs/` is
gitignored on `develop` and never reaches `main`, so accumulation is
the user's housekeeping concern.

## Review report (chat-side)

After the merger plans every overwrite / fold / preserved-as-user
decision, the user sees a single `AskUserQuestion` rendered review
report BEFORE any byte hits disk. Sections:

1. **Heading diff.** New / renamed / deleted plugin headings.
2. **Block overwrites.** Every section where plugin v2 content
   differs from consumer; one line per block.
3. **Auto-folds.** Deleted-section gap content folded into surviving
   headings; recomposed text shown so the user can revert.
4. **Plugin internal-behavior changes** (typical example:
   `ai_context/instructions.md` plugin-controlled rules) — flagged
   as informational; the merger does not block on them but surfaces
   them so the user notices unintended overwrites.
5. **User-content preserved.** Consumer-only headings + gap content
   listed verbatim (truncated tail if very long), to confirm nothing
   was silently dropped.

After review, three buttons: **Apply all**, **Apply selected**
(checkbox UI), **Cancel**.

## Maintainer burden

Zero. The plugin maintainer's contract is:

- New section → add the heading with the `<!-- holo:heading -->`
  marker; wrap the body in `<!-- holo:section start --> … <!-- holo:section end -->`.
- Edit a section → just edit. Inside the existing block markers,
  whatever the maintainer commits IS the new canonical content.
- Delete a section → delete the heading line + block markers + block
  body. Done.

There is NO content hash, NO version field, NO lint that needs
syncing. The marker presence itself is the entire signal. This is
deliberate: prior alternatives (per-section version numbers, content
hashes, last-modified timestamps) all added maintenance overhead at
the point of every edit, and any forgotten update silently broke the
detection. Marker presence is impossible to forget — if the section
has a marker it ships as plugin canonical; if not, it ships as user
content.

## Collaboration interface with [T-INIT-UPDATE-SMART-MERGE]

The unified extract-and-reformat smart-merge pipeline (separate
todo, downstream of this one) consumes the sentinel marker via the
Python helper API `scripts/sentinel_parse.py` (Phase 5, LIVE):

```python
# scripts/sentinel_parse.py — canonical parser API

def parse(path: pathlib.Path | str) -> ParsedFile:
    """Read a sentinel-aware file and return a structured view."""

@dataclass(frozen=True)
class ParsedFile:
    preamble_user_gaps:     list[Gap]    # before any heading
    preamble_plugin_blocks: list[Block]  # before any heading
    sections:               list[Section]  # one per H2 heading

@dataclass(frozen=True)
class Section:
    heading_text:  str         # e.g. "Session Start" (marker stripped, leading `## ` stripped)
    plugin_owned:  bool        # True iff `<!-- holo:heading -->` present on the H2 line
    plugin_blocks: list[Block] # sentinel-bracketed body content (in source order)
    user_gaps:     list[Gap]   # text between blocks (or full body if no blocks)

@dataclass(frozen=True)
class Block:
    start_line: int   # 1-based line number of `<!-- holo:section start -->`
    end_line:   int   # 1-based line number of `<!-- holo:section end -->`
    body:       str   # content between start/end markers, joined with `\n`, markers excluded

@dataclass(frozen=True)
class Gap:
    start_line:  int           # 1-based line number of first line in the gap
    end_line:    int           # 1-based line number of last line in the gap
    body:        str           # raw gap content, joined with `\n`, no trimming
    after_block: int | None    # index into Section.plugin_blocks, or None for "before any block"
```

The extract-and-reformat merger calls `parse(consumer_path)` and
`parse(plugin_template_path)` and then drives the merge decisions
listed above (heading diff, block overwrite, gap preservation,
post-deletion fallback). The merger does NOT re-derive ownership
rules from prose — it asks the parser.

Markdown-aware fence-skip + MAINTENANCE three-comment encoding are
fully implemented in the parser; consumers do not re-implement.
**Multi-block-per-section is fully supported by the data model**
(`Section.plugin_blocks` is a list; `Gap.after_block` indexes into
that list); downstream consumers can interleave plugin blocks and
user gaps as the design allows. PROGRESSIVE marker lines are NOT
stripped at parse time — bodies are preserved raw; consumers apply
domain-specific normalization (e.g. `holo_update_check.py`'s
`_normalize_block_for_diff` strips PROGRESSIVE for
`sentinel_layout_drift` sub_shape `block_content_drift` byte-diff,
but the canonical parser itself preserves the original text so other
consumers can keep or skip the markers per their need).

Run `python3 scripts/sentinel_parse.py --self-test` to validate the
parser; the suite covers fence-aware H2 detection, preamble blocks,
multi-section files, multi-block sections, consumer-orphan headings,
user-added (unmarked) headings, and the MAINTENANCE-block encoding.

## Phase map

This design ships in five phases. Phase 1 (this round) is design
only; Phase 2-5 land sequentially in separate `/go` runs.

| Phase | What lands | Files touched | Status |
|---|---|---|---|
| 1 | Design doc + decisions entry | `docs/architecture/section-version-sentinel.md`, `docs/architecture/README.md`, `ai_context/decisions.md` | ✅ LIVE |
| 2 | Marker-bearing templates (hand-maintained from this phase forward; the original one-shot bootstrap script that produced them was removed in T-SENTINEL-MECHANICAL-REVERT — see below) | `templates/project-skeleton/**/*.md` (annotated); `templates/project-skeleton.zh/**/*.md` (annotated) | ✅ LIVE |
| 3 | `/holo:update` adds heading-list diff + block-content drift detection | `commands/update.md`; `scripts/holo_update_check.py` (new finding categories `section_content_drift`, `heading_drift`); `docs/architecture/drift-detection.md` | ✅ LIVE |
| 4 | `/holo:init` copies marker-bearing templates (notice ships in template preamble sentinel block); snapshot path wired into smart-merge; `section_content_drift` auto-fix branch | `commands/init.md`; `templates/project-skeleton/CLAUDE.md` + `AGENTS.md` + ZH mirrors (preamble notice); `scripts/holo_update_check.py` (`take_snapshot` + `_rewrite_sentinel_block` + `fix_section_content_drift`); `logs/file_snapshots/` adopted | ✅ LIVE |
| 5 | Parser API surface (`scripts/sentinel_parse.py`) for downstream [T-INIT-UPDATE-SMART-MERGE] | `scripts/sentinel_parse.py` (new, canonical `ParsedFile` / `Section` / `Block` / `Gap` / `H1` API) | ✅ LIVE |
| 5+ | Design refinement (close issues + revert over-engineering): H1 marker injection (parallel to H2); PROGRESSIVE + standalone-line `<...>` placeholders moved to gap territory (out of sentinel blocks); revert Phase 4 `section_content_drift` auto-fix back to report-only; remove Phase 5 `apply_heading_rename` + Step 3.1.5 LLM rename correlation (over-engineering — subsumed by [T-INIT-UPDATE-SMART-MERGE] extract-and-reformat smart-merge) | `scripts/sentinel_parse.py` (`ParsedFile.h1` field); `scripts/holo_update_check.py` (H1 detection, drop `apply_heading_rename`, unwire `fix_section_content_drift` from `run_fix`); `templates/project-skeleton/**/*.md` (re-annotated); `commands/update.md` (drop Step 3.1.5, revert heading_drift + section_content_drift to report-only); `docs/architecture/drift-detection.md` (revert auto-fix scope); `ai_context/decisions.md` #18 (extract-and-reformat principle); `ai_context/conventions.md` row 165 | ✅ LIVE |
| 6 (cleanup) | Remove mechanical-marker injection paths that violated #18 (delete `scripts/sentinel_bootstrap.py` + `unmarked_heading_check` / `unmarked_section_check` deterministic auto-fix) — T-SENTINEL-MECHANICAL-REVERT Phase 1 + 2 (docs cleanup) | `scripts/sentinel_bootstrap.py` (deleted); `scripts/holo_update_check.py` (deleted 4 functions + wiring); doc tree purged of `unmarked_*` / decision #20 / bootstrap-script references | ✅ LIVE |

The Phase 5 API is exposed by this todo but the consumer (the
extract-and-reformat merger) lands in its own todo. Phase 1-4 are
internally consistent and ship the consumer-visible behavior; Phase
5 is the integration seam.

## Out of scope

- **Hash / version / lint of section bodies.** Explicitly rejected
  to keep maintainer burden zero. Marker presence carries all the
  information the merger needs.
- **Localizing plugin-owned headings.** Translating a heading text
  while keeping the marker is forfeited on the next upgrade.
  Consumers who need localized headings fork the plugin; deleting the
  marker is not an escape hatch — the next `/holo:update` re-aligns
  sentinel structure via extract-and-reformat smart-merge (per
  `ai_context/decisions.md` §Skill Implementation #18).
- **Plugin upgrades that restructure file shape** (renaming
  `ai_context/foo.md` → `ai_context/bar.md`, splitting a file).
  Handled separately by `holo_update_check.py`'s template-file-add /
  template-file-delete categories, not by the sentinel pass.
- **Cross-file content moves** (plugin moves a section from
  `ai_context/A.md` to `ai_context/B.md`). The sentinel sees this as
  "delete in A + add in B" — the user's gap content in A is folded
  per the post-deletion fallback; the user is responsible for
  manually moving any analogous content to B if relevant.
