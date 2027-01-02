---
name: compress-ai-context
description: Prune stale + compress bloated ai_context entries; migrate old single-file decisions logs to the two-tier index + archive format. Triggers: /compress-ai-context / compress ai_context / prune stale ai_context entries / migrate decisions format.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (prune deletions, compress patches, snapshot files copied, follow-up todo entry written into `docs/todo_list.md`, the trailing reminder line if redirected to a file) uses `content_language`; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / progress-tool entry `content` / scan summary printed in chat / per-entry preview wrappers / final wrap-up status line) uses `conversation_language`. Code identifiers, file paths, field names, frontmatter keys, section headings (`## Decisions`, `### [T-XXX]`), and structural prefixes (`Step N:`, `PRUNE:`, `COMPRESS:`, `SNAPSHOT:`, etc.) stay English regardless.

# /compress-ai-context — Prune stale + compress bloated ai_context entries

> **After a context compaction only the first part of this file stays loaded.** If the text of the step you are about to run is not in view, re-read this file from disk before acting.

Maintenance counterpart to `/update-docs`: that skill adds narrative to `ai_context/` + `docs/`; this one trims and relocates existing `ai_context/` content to fit the compactness contract. Three phases, each opt-in or conditional: **prune** stale entries (Steps 2–4), **migrate** fat-format `ai_context/decisions.md` entries to the two-tier index + archive pair (Step 4.5), **compress** bloated-but-accurate entries by moving rationale into linked docs (Steps 5–7); then verify and offer rollback (Step 8). The main agent is the **coordinator** — asks, plan freeze, snapshots, `docs/` writes, gates, verification aggregation; per-file work on `ai_context/` files goes to parallel sub-agents above a size threshold.

**<scripts>** = the directory of the two scripts used here: `scripts/` next to this file when it is there (the `.agents/skills/` mirror carries a copy), otherwise `../../scripts` from this file (the plugin's own). Put the real path in.

## Invariants

Damage to `ai_context/` goes unnoticed — every later session starts from it. These hold in every step:

1. **Snapshot before writing.** Each writing phase freezes its plan first; then the coordinator calls `take_snapshot(target_root, slug=…, file_paths=[every file in the frozen plan])` (in `<scripts>/holo_update_check.py`) once, before the first `Edit` — slugs `compress-ai-context-prune` (Step 4a), `compress-ai-context-migrate` (Step 4.5b), `compress-ai-context-compress` (Step 7a). Not at skill start, not per Edit, never by a sub-agent. **Rollback = copy files back from that phase's snapshot dir.**
2. **Gap content only.** Parse every `ai_context/` file with `<scripts>/sentinel_parse.py`; scan for candidates and edit only in the content between sentinel blocks (the blocks belong to `/holo:update`). Re-parse every edited file afterwards (Step 8a).
3. **Migration moves text verbatim** — no translation, no re-authoring, numbers unchanged. The index entry becomes statement + `→ docs/decisions.md #N` in ≤ 200 characters; an entry already in the archive is never appended again. After migration the index and archive `#N` sets are equal (Step 4.5d gate).
4. **Nothing is dropped silently.** Every over-threshold entry is either compressed or listed as deferred with a reason the user sees; thresholds are never raised to shrink the list.
5. **Shared files have one writer.** A sub-agent edits only its assigned `ai_context/` file; everything under `docs/` is written by the coordinator, serially.
6. **Sub-agents run at the coordinator's own model and effort** — no downshift, for compression and verification alike.

## Step map

| Step | Role | Asks | Writes |
|---|---|---|---|
| 0 | load `skills_config` + the compactness contract | – | – |
| 1 | migration probe + gateway ask | prune? migrate? | – |
| 2 | prune scan | – | – |
| 3 | prune per-case ask (stale entry with live refs) | per case | – |
| 4 | prune apply (4a snapshot) | – | `ai_context/`, `docs/todo_list.md` |
| 4.5 | decisions format migration (conditional; 4.5d gate) | only on gate failure (→ 8c) | `ai_context/decisions.md`, `docs/decisions.md` |
| 5 | compress scan → proposals → plan freeze (scatter at ≥ 8) | – | – |
| 6 | plan report + confirmation ask | confirm / tweak / cancel | – |
| 7 | compress apply (7a snapshot) + 7d completion gate | – | `ai_context/`, `docs/` |
| 8 | verify (8a scripts, 8b three LLM axes) → 8c rollback ask → 8d wrap-up | only when something is flagged | restore on rollback |
| 9 | commit hand-off | commit? | – (`/commit` does) |

## Progress

Track the steps so a long run cannot lose its place:

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 0 ~ Step 9 before starting (`Step N: <title>`, all `pending`); insert the Step 4.5 entry only once Step 1's probe has fired and the user confirmed migration; on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: mark it `completed` and print `Step N skipped (reason: …)`. Steps 2–4 are skipped together when the Step 1 prune answer is "no".

**<ask tool>**: Claude → `AskUserQuestion` (max 4 questions per call, batch beyond); other runtimes → list questions + options in the response and let the user answer in one pass (same batches of 4).

## Sub-agent briefs

> **Every sub-agent brief ends with** (Step 5b scan, Step 7b apply, Step 8b verify): (a) "Reply in `conversation_language`=`<value>`; write any disk content in `content_language`=`<value>`"; (b) the files it reads — its assignment plus what its step lists; it does not read the rest of `ai_context/`. Model and effort per `CLAUDE.md` / `AGENTS.md` §Delegation, never above your own — and in this skill never below it either: scan, apply and verification agents all inherit the coordinator's model and effort, because a wrong compression or a missed loss in `ai_context/` goes unnoticed.

No sub-agent calls `take_snapshot`, and none writes outside its assignment (invariants 1 and 5); Step 8b agents write nothing at all.

## Step 0: Load skills_config

Read `ai_context/skills_config.md` and apply the contract in its header: file or a required `##` header missing → stop and report what is missing; body `(none)` or empty → skip the related step; a listed path that does not exist → stop and report the drift.

This skill uses: `## Language` (both axis values), `## Timezone` (dates this skill stamps itself, e.g. the Step 4c todo slug; snapshot directory names are stamped by the helper), `## Activity sources` (TODO list path for the Step 4c follow-up todo). The snapshot root (`## File snapshots`, default `<target_root>/logs/file_snapshots/`) is resolved by `take_snapshot` itself — callers do not pass it.

Also read **the compactness contract**: rule 5 (`Compactness Requirements`, or its localized title) of the MAINTENANCE block at the top of `ai_context/conventions.md` — four bullets. This skill enforces it and passes it on verbatim from there; the bullets are not copied into this file.

Thresholds used by the scans: **entry > 5 lines** follows the contract's "≤ 5 lines per entry" target; **file > 150 lines** is this skill's own trigger, defined here and nowhere else.

## Step 1: Gateway ask (prune + migration opt-in)

**Migration probe (deterministic, before the ask)**: run

```
python3 -c "import sys, json; sys.path.insert(0, '<scripts>'); \
from holo_update_check import decisions_fat_format_check; \
print(json.dumps(decisions_fat_format_check('.')))"
```

Non-empty result = `ai_context/decisions.md` still carries fat-format entries (block > 3 non-empty lines, or over 200 characters, or no `→ docs/decisions.md #N` pointer) → carry `<fat_entries>` (the finding list) into the ask. Empty result / file absent → no migration question; `<fat_entries>` = ∅.

Ask via **<ask tool>** — one batched call; question 2 only when `<fat_entries>` ≠ ∅:

Question 1: `Scan ai_context for stale entries to prune before compressing?`

1. **No — compress only (recommended; faster)** — skip Steps 2–4 (prune phase)
2. **Yes — prune first, then compress** — enter Steps 2–4 (prune phase)

Question 2 (only when there are such entries and `docs/decisions.md` exists; without that file print `docs/decisions.md missing — run /holo:update first` and do not ask): `Detected <N> decisions entries in the old single-file format. Migrate to the two-tier index + archive format (ai_context index + docs/decisions.md) before compressing?`

1. **Yes — migrate (recommended)** — enter Step 4.5 after the prune phase (or directly, when prune was declined)
2. **No — keep the current format** — skip Step 4.5; fat entries are then eligible for plain compression in Step 5 like any other bloated entry, and `/holo:update` will keep surfacing them as `decisions_fat_format` findings

Default = Q1 option 1 (no) + Q2 option 1 (yes). Prune is opt-in because stale detection is an LLM judgment plus a whole-repo grep — slow, and it should be asked for, not implied. A declined migration stays declined for the whole run (no re-ask).

## Step 2: Prune scan (when Step 1 = yes)

For each of the 5 ai_context files (`decisions.md` / `conventions.md` / `requirements.md` / `architecture.md` / `handoff.md`):

1. **Parse via `<scripts>/sentinel_parse.py`** (`parse(path) -> ParsedFile`). Consider only gap content (`ParsedFile.preamble_user_gaps` + each `Section.user_gaps`); skip `preamble_plugin_blocks` + each `Section.plugin_blocks`.

2. **File-type starter heuristics** — they raise candidates for inspection and are not sufficient evidence on their own:
   - `decisions.md` — pointer-target file/function in the `→` line does not exist; entry self-marks `superseded by #N`; entry references a removed/renamed module that `grep` cannot find.
   - `conventions.md` — Cross-File Alignment row lists files that no longer exist; row's lockstep relationship references a removed flow.
   - `requirements.md` — paired `docs/requirements.md §N` section absent; requirement references a removed feature.
   - `architecture.md` — referenced `docs/architecture/<topic>.md` / module / file absent.
   - `handoff.md` — referenced command / skill no longer in `commands/` or `skills/`; `## Next Steps` table row references a todo already in `docs/todo_list_archived.md ## Completed` / `## Abandoned`.

3. **Semantic judgment** (the main driver): read each entry and judge — is it still aligned with the current architecture / requirements? Was the decision overturned by a later one (search `ai_context/decisions.md` for newer #N entries on the same topic)? Has the referenced module / file / flow been removed or restructured? This judgment, not the heuristics, sets the `stale` verdict.

4. **Live-reference grep** for each `stale` candidate. Scope = `repo - logs/ - docs/todo_list_archived.md` (the two historical roots; references inside them do not count as live). Search for the entry's stable identifier (e.g. `decisions.md #19`; a conventions row title; a requirement number) plus its key terms (module names, file paths it mentions). Classify each candidate as `stale + no live refs` (safe orphan) or `stale + has live refs` (needs a user decision).

Report the scan in chat: per file, entries scanned and stale count split into orphan / with live refs, then the total.

0 stale candidates → print one line `0 stale entries found, prune phase no-op` and leave the prune phase (Steps 3–4 skipped; continue with Step 4.5 when migration was confirmed, otherwise Step 5).

## Step 3: Prune per-case ask (only when `stale + has live refs` set is non-empty)

For each `stale + has live refs` case (batched up to 4 questions per **<ask tool>** call; batch beyond if > 4 cases):

Question: `Stale entry "<file>:<entry-id-or-title>" still has N live ref(s) at <file:line>, <file:line>, … . How to handle?`

1. **Auto-prune + create follow-up todo (recommended)** — delete the entry; defer the dangling-ref cleanup to a new bundled `T-XXX` entry created in Step 4 (single todo per skill invocation, listing all such dangling refs as its change manifest).
2. **Auto-prune + leave dangling refs** — delete the entry; leave the live refs in place (they'll grep-fail; user accepts the broken state).
3. **Skip (keep entry as-is)** — do not prune; entry stays even though it was judged stale.

`stale + no live refs` cases are not asked — they go straight to apply in Step 4; the snapshot and the Step 8 verify + rollback ask are their safety net.

## Step 4: Prune apply

New content written here (the follow-up todo entry) follows the compactness contract and is disk-bound → `content_language`.

a. **Snapshot** (invariant 1): by the end of Step 3 the prune plan is frozen (which entries are deleted + whether a follow-up todo is needed). Before any `Edit`, call `take_snapshot(target_root, slug='compress-ai-context-prune', file_paths=[touched ai_context files + docs/todo_list.md if a follow-up todo will land])` once, covering all files in the frozen plan. Capture the returned snapshot dir path for the wrap-up.

b. **Apply each pruned entry via `Edit`** (one `Edit` per entry; no batched `replace_all`), coordinator-serial — prune touches a handful of entries, so safety outweighs parallelism. `decisions.md` entries: delete the block and do not renumber the survivors (`decisions.md §Format` global append-only rule). `conventions.md` rows: delete the table row only. All 5 files: also remove a `---` separator or trailing blank line that the deletion leaves redundant.

c. **Create the bundled follow-up todo** (only if ≥ 1 case picked "Auto-prune + create follow-up todo"): append one new entry to `docs/todo_list.md ## Next` with a slug like `T-PRUNE-DANGLING-REFS-<YYYYMMDD>`, its body listing each dangling ref as a change-manifest bullet (file:line + short context). Update the top `## Index` Next sub-table per `docs/todo_list.md "## File guide → Index maintenance"`.

d. **Report** in `conversation_language`: how many orphan entries were deleted, how many were deleted with dangling refs (and the todo id that logs them), how many were kept by Skip, and the line `SNAPSHOT: <snapshot dir>`.

## Step 4.5: Decisions format migration (conditional — Step 1 Q2 = yes)

> **Language**: disk-bound — the rewritten index entries and any section header created in the archive land in `content_language` per `ai_context/skills_config.md §Language`. Entry text being moved is copied verbatim — never translated, never re-authored (invariant 3).

Runs only when Step 1's probe fired and the user picked "Yes — migrate".

a. **Precondition**: `docs/decisions.md` must exist. If absent, stop this step and print `docs/decisions.md missing — run /holo:update first (its --fix lands the archive template), then re-run /compress-ai-context`. Do not hand-author the archive skeleton here — landing templates is `/holo:update`'s job.

b. **Snapshot** (invariant 1): `take_snapshot(target_root, slug='compress-ai-context-migrate', file_paths=['ai_context/decisions.md', 'docs/decisions.md'])` — once, before any Edit. The plan is the `<fat_entries>` list from Step 1 — but when the prune phase (Steps 2–4) deleted or edited any `ai_context/decisions.md` entry, re-run the Step 1 probe first and use the refreshed list (the Step 1 list predates those edits).

c. **Migrate each fat entry** (coordinator-serial; one entry = one pair of Edits; process in file order):
   - **Move**: append the entry's full text **verbatim** to `docs/decisions.md`, under a theme section matching the entry's section in the index (create the `## <section>` header in the archive if absent, mirroring the index's section order; remove the archive's PROGRESSIVE `_(none yet — …)_` marker on first landing). Keep the entry's number unchanged.
   - **Rewrite**: replace the index entry's body with the index form — decision statement distilled from the entry's first sentence(s) + `→ docs/decisions.md #N` pointer, **1–2 lines AND ≤ 200 characters total** (the `§Format` contract the Step 1 probe enforces). No fact inversion, no dropped negation; boundaries / measurements / history stay in the archive text only.
   - **Over-long-but-already-pointered entries** (pointer present + an archive entry under the same `#N` already exists; flagged only for exceeding the character ceiling) take the **index-side-only** path: do not append to the archive again — that would duplicate `#N`. First fold any fact the index line carries but the archive entry lacks into the existing archive entry, then distil the index line in place.
   - Entries within both bounds (≤ 3 non-empty lines AND ≤ 200 characters AND pointer present) are untouched even if they sit between fat ones.

d. **Verify before proceeding** (hard gate; any failure → print the failure + jump to Step 8c's rollback ask, scoped to the `_compress-ai-context-migrate/` snapshot from 4.5b instead of the compress snapshot; on rollback, the run continues into Step 5 with the migration undone):
   - Numbering lockstep: the sorted `#N` set of index entries == the sorted `#N` set of archive entries (both from `^N. ` line-starts, HTML comments stripped).
   - No dangling refs: every `decisions.md #N` / `docs/decisions.md #N` reference outside `logs/` resolves in the index.
   - Probe re-run: the Step 1 probe command now returns `[]`.

e. **Report** (the migration summary; Step 8d carries it into the wrap-up) in `conversation_language`: how many entries moved to `docs/decisions.md` and which sections were created; that the index is in 1–2-line form with numbering lockstep verified (`#min–#max`, entry count); and the line `SNAPSHOT: <snapshot dir>`.

## Step 5: Compress scan + plan freeze (scatter-gather)

**Trigger** (per file): file > 150 lines OR any single entry > 5 lines (Step 0 says where each number comes from). Files matching neither are skipped silently. The decisions index's own tighter 1–2-line target is enforced at write time by `/go` / `/update-docs` and by Step 4.5's migration; this scan does not re-check it.

**Landing-target routing**: when a bloated entry lives in `ai_context/decisions.md` (two-tier index form), its compression moves the surplus into the paired `docs/decisions.md` entry (same `#N`; lockstep pair) instead of a `docs/architecture/<topic>.md` landing.

a. **Coordinator pre-scan**: parse each of the 5 ai_context files via `<scripts>/sentinel_parse.py` (gap content only, same as Step 2). Produce a stable list `bloated_ids = [(file_path, entry_id), ...]` using the thresholds exactly as stated (entry > 5 lines OR file body > 150 lines). Do not raise them "to limit scope": the coordinator both counts and acts on this list, so a relaxed threshold satisfies the 5d coverage invariant on a smaller set and defeats it. Set `<total_bloated> = len(bloated_ids)`. Entry-id is the stable identifier the file's format provides (`decisions.md` #N / `conventions.md §<section>` / `requirements.md` #N / `architecture.md §<section>` / `handoff.md §<section>.<row-label-or-bullet-keyword>`).

b. **Dispatch gate** (hard):
   - `<total_bloated> ≥ 8` → **must scatter**: dispatch up to 5 sub-agents in parallel, one per file that has ≥ 1 bloated entry. Each brief carries: (i) its file path; (ii) the gap content; (iii) the compactness contract's four bullets, copied verbatim, which the agent reads before classifying; (iv) the classification rubric of 5c; (v) the tail from §Sub-agent briefs. It may read `docs/` to find landing targets; it edits nothing in this step.
   - Inline mode at or above the threshold is not allowed for efficiency reasons — a single agent working through every file runs out of context and compresses only a subset, which is the failure the scatter design exists to prevent. Invalid reasons (coordinator preference in disguise): `I have all files in context already`; `context budget too tight`; `to save tokens / API cost`; `dispatch is slow`.
   - Only structural unavailability that the runtime cannot fix mid-run permits inline fallback (e.g. `harness lacks Task/sub-agent dispatch primitive`; `parallel-tool-use disabled in this client`; `sub-agent quota exhausted for this session`). Before falling back, print one line `scatter-mode unavailable: <runtime reason>` so the user sees the deviation and can decide.
   - `<total_bloated> < 8` → **inline mode permitted**: the coordinator classifies the entries serially; no dispatch.

c. **Per-entry classification** (sub-agent in scatter mode, coordinator in inline mode):
   1. **Identify the linked-doc target** — usually the entry's `→` pointer line (`→ docs/architecture/<topic>.md`); with no explicit pointer, grep `docs/` for the entry's key terms to find a plausible existing doc. No target at all → the new-doc case (rare).
   2. **Classify** as:
      - **(a) doc already covers rationale** — the linked doc already documents what this entry contains; compression removes the duplication, leaving a one-line decision + one-line rationale + pointer in ai_context. Decisions-index carve-out: for `ai_context/decisions.md` entries in the two-tier form the compressed shape is statement + `→ docs/decisions.md #N` pointer only — the rationale line lands in the paired archive entry, never stays in the index.
      - **(b) rationale needs landing in docs first** — the linked doc exists but does not cover this entry's rationale yet; compression includes a docs/ patch that lands the rationale, then trims ai_context.
      - **(c) no linked doc exists** — needs a new `docs/architecture/<topic>.md` file; rare; flagged in the plan so the user can confirm before a new file is written.
   3. **Propose the patch** (no Edit in this step) — record the proposed compressed body for ai_context + the proposed docs landing block + the docs target path + the classification tag.

d. **Plan merge + conflict resolution + coverage invariant** (coordinator, after sub-agents return / inline proposals are collected):
   - **Merge** all proposals into one plan: `{proposed_ids: [(file_path, entry_id), ...], proposed_edits: {file_path: [{entry_id, classification, body}, ...]}, deferred_ids: [(file_path, entry_id), ...], deferred: [{file_path, entry_id, rationale}, ...], docs_landings: [{target, classification, body}], new_doc_files: [path]}`. `proposed_ids` and `deferred_ids` are flat id lists derived from `proposed_edits` / `deferred`, kept for the union check.
   - **Conflict resolution**: when several ai_context entries land rationale into the same docs file, the coordinator fixes the merge order and produces one combined docs Edit for that target (section ordering preserved, overlapping rationale deduplicated). Sub-agents do not see each other's proposals.
   - **Coverage invariant (hard — blocks plan freeze)**: every id in `bloated_ids` appears in the plan exactly once, either as a compress entry with a proposed body in `proposed_edits` or as a `deferred` entry with a one-line rationale: `set(proposed_ids) | set(deferred_ids) == set(bloated_ids)` AND `set(proposed_ids) & set(deferred_ids) == ∅`. No entry is left out "to stay safe" or "to limit scope" — an omission is always a `deferred` entry whose rationale the user sees in Step 6, and the rationale names a structural reason, not a preference. Valid: `entry is self-marked inherently uncompressible per its body text`; `entry already ≤ 5 lines, only marginally over target`; `entry's linked-doc target does not yet exist and creating a new doc is out-of-scope for this round`. Invalid: `entry is large but I want to stay conservative`; `entry's rationale feels load-bearing to me`.
   - **Plan freeze**: the full set of files to be touched (ai_context source files + docs targets + new doc files + possibly `docs/architecture/README.md` Contents) is fixed and both set conditions hold. This file list feeds Step 7a's snapshot call.

e. **Report the scan** in chat: per file, entries scanned and bloated (split by classification); the total and file count; the mode (scatter with N sub-agents, or inline); the thresholds used; the docs landing targets (new files marked). The total is the full `<total_bloated>` from 5a — the same number 5d's invariant and Step 6's ratio use — never a narrowed "will focus on N" subset.

0 bloated entries → print one line `0 bloated entries found, compress phase no-op` and skip to Step 8.

## Step 6: Simple plan report + single batched ask

**Print the plan report** — one line per entry; no before/after snippets and no landing-block bodies: the safety net is the Step 7a snapshot plus Step 8's verify and rollback ask, not a preview. The header shows the coverage ratio so the user sees at once whether the plan was scoped down; `M + D == T` is the 5d invariant, and a ratio that does not add up is a reason to reject the plan.

```
COMPRESS plan (<M> planned / <T> total bloated ; <D> deferred — coverage invariant: <M>+<D>==<T>):
  classification breakdown: <X> already-covered / <Y> needs-docs-landing / <Z> new-doc-file
- ai_context/decisions.md:
  - #<N> → (a) <docs-target-path>
  - #<N> → (b) <docs-target-path>
- ai_context/architecture.md:
  - §<section>.<label> → (a) docs/architecture/<topic>.md
Deferred (<D> entries — not compressed this round):
- ai_context/decisions.md #<N> → "self-marked inherently-uncompressible per entry body"
- ai_context/architecture.md §<section> → "list of directory bullets, each ≤ 1 line; no rationale to push elsewhere"
Docs landing schedule (coordinator-owned, serial):
- docs/architecture/<topic>.md — 3 entries (0 need new rationale)
- docs/architecture/<topic>.md — 1 entry (1 needs new rationale appended)
- (NEW) docs/architecture/<topic>.md — only present if classification (c) appeared
docs/architecture/README.md Contents update: yes / no (yes if any (c))
Snapshot target: <snapshot_root>/<YYYY-MM-DD_HHMMSS>_compress-ai-context-compress/   (default snapshot_root = logs/file_snapshots/, configurable via ai_context/skills_config.md ## File snapshots)
```

Line formats: planned `<entry-id> → <classification>(a/b/c) <docs-target-path>`; deferred `<entry-id> → "<rationale>"`. No body text. The classification tag lets the user spot a mis-classification; the printed rationale lets them spot scope evasion.

Ask via **<ask tool>** — one question, three options. The recommended option commits to the full planned set; deferring an entry is something the user chooses via Tweak, never the default the coordinator steers toward.

Question: `Proceed with compress plan above? (<M> planned / <D> deferred; review the Deferred list — any rationale that looks aesthetic rather than structural should be rejected via Tweak)`

1. **Compress all <M> planned entries (recommended — coordinator commits to the full planned set)** — proceed to Step 7. Picks up only the entries already in `proposed_edits`; the `<D>` deferred entries stay untouched per their printed rationale. Picking this option means the user has read the Deferred list and accepts every rationale; deferred entries do not count as gate-fail residue in Step 7d.
2. **Tweak — move entries between planned ↔ deferred** — wait for the user's free-form tweak instruction (typical: "promote #19 from deferred to compress, the 'inherently-uncompressible' rationale is no longer valid"; "demote #14 to deferred, the docs landing scope is too invasive"; "re-route entry Y to docs/<other>.md"; "rework entry Z classification (b) → (a) because the rationale is already covered"); the coordinator updates the plan, re-validates the coverage invariant (`M + D == T`), re-prints the report, re-enters Step 6.
3. **Cancel — drop all compress patches** — abort the compress phase; prune-phase changes (if any) stay landed; skip to Step 8 wrap-up.

The ask tool's auto-appended "Other" covers free-form responses (e.g. "apply 1 / 3 / 5, drop 2 / 4"). Keep option labels concise. Do not fall back to a full per-entry preview: a user who wants to see the proposed bodies inspects the snapshot diff after Step 7 and reverts specific entries through the Step 8 rollback ask.

## Step 7: Compress apply (scatter-gather) + completion gate

> **Language**: disk-bound — compress patches (ai_context entry shrinks + docs/ rationale landings + new-doc files) are written in `content_language` per `ai_context/skills_config.md §Language`. Snapshot files are byte-copies of the source.

The compressed bodies written here follow the compactness contract (Step 0). Its accuracy bullet outranks its length target: whatever leaves `ai_context/` must be present in the linked doc.

a. **Snapshot** (invariant 1): by the end of Step 6 the compress plan is frozen (per-file entry list + docs landing schedule + new-doc files + `docs/architecture/README.md` Contents flag). Before any `Edit`, call `take_snapshot(target_root, slug='compress-ai-context-compress', file_paths=[every ai_context file touched + every docs/ landing target + every new-doc path + docs/architecture/README.md if Contents update is scheduled])` once, covering all files in the frozen plan — before any sub-agent is dispatched. Capture the returned snapshot dir path for the wrap-up.

b. **Sub-agent apply (parallel, ai_context only)**: dispatch one sub-agent per ai_context file that has ≥ 1 entry in the compress plan (max 5 in parallel; same mode as Step 5b — scatter dispatches sub-agents, inline runs this sub-step coordinator-side, serially). Each brief carries:
   - Its file path + the exact list of `(entry-id, classification, compressed_body)` triples for that file, from the frozen plan.
   - The compactness contract's four bullets, copied verbatim.
   - The instruction: **only Edit your assigned ai_context file**; no Edit to docs/, README.md, or any file outside your scope. One `Edit` per entry (no batched `replace_all`).
   - The tail from §Sub-agent briefs.

   Sub-agents return per-entry success / failure to the coordinator. They do not see each other's files.

c. **Coordinator apply (serial, docs / new-doc / Contents)**: after all sub-agents return success, the coordinator applies the docs landing schedule one write at a time — parallel writers on one docs file would overwrite each other:
   - For each existing docs target in the schedule: one `Edit` appending the combined rationale block produced by Step 5d's conflict resolution (a single Edit per `docs/architecture/<topic>.md` however many entries land there; a `docs/decisions.md` landing goes into the paired `#N` entry, per Step 5's routing).
   - For each new-doc path (classification (c)): one `Write` creating `docs/architecture/<topic>.md` with header + rationale body.
   - If any new doc was created and `docs/architecture/README.md` exists: one `Edit` updating its Contents index, inserting the new entry per the file's existing alphabetical / topical order.

d. **Completion gate (re-scan + residue classification)**: re-run the Step 5 trigger check across the 5 ai_context files (file > 150 lines OR any single entry > 5 lines). Classify each entry that is still bloated against Step 6's frozen `deferred` list — the one the user saw and approved:
   - **deferred-by-design** — the entry-id is in the `deferred` list. Not a gate failure: print one line `residue: <N> entries deferred-by-design per Step 6 plan (acceptable):` followed by the list, and continue. Does not block Step 8.
   - **missed-by-coordinator** — the entry-id is not in the `deferred` list: it was in `proposed_edits`, the user expected it compressed, and the apply did not bring it under the trigger. This is a hard gate failure. Print `COMPRESS completion-gate FAILED — <N> entries planned but not compressed:` followed by the residual list (file:entry-id + reason: file-still-too-long / entry-still-too-long + which sub-agent / Edit was responsible if known). The user can choose: (i) re-run `/compress-ai-context` (it picks up the residue); (ii) accept the residue (the entry stays bloated until the next round); (iii) roll back: Step 8c then asks, whatever the other checks say.

   The split keeps a user-approved deferral from looking like a silently skipped entry — one list governs both what the user agreed to skip (Step 6) and what counts as acceptable residue here.

e. **Report** in `conversation_language`: entries compressed and across how many ai_context files (sub-agents dispatched / failed, or inline); docs landings (appended to existing files / new files, with paths); whether `docs/architecture/README.md` Contents was updated; the completion-gate result (`✓` no residue / `✓ <N>` deferred-by-design / `✗ <N>` missed-by-coordinator — hard FAIL, list above); and the line `SNAPSHOT: <snapshot dir>`.

## Step 8: Multi-axis verify + rollback ask + wrap-up

> **Language**: everything from here to the end of the run is user-facing, and it follows disk writes and sub-agent reports that may come back in English. Before rendering, re-echo verbatim `conversation_language=<value>` · `content_language=<value>` from §Language. Verification result lines, the rollback ask (prompt + option labels), the wrap-up and the `/commit` reminder → `conversation_language`; `✓` / `✗` / `axis:` / `SNAPSHOT:` / file paths stay English.

### a. Scripted fast-fail (always runs)

Cheap and deterministic; a failure here means the apply phase broke something structural and the user should likely roll back.

1. **Sentinel integrity**: `python3 "<scripts>/sentinel_parse.py" --self-test`. Failure → flag `axis: sentinel — script self-test FAILED`.
2. **Sentinel parse on touched files**: for each ai_context file touched by this run, re-parse via `<scripts>/sentinel_parse.py`'s `parse(path)`; failure → flag `axis: sentinel — <path> parse FAILED`. Edits are confined to gap content, so a failure here means something went wrong.
3. **Drift sanity** (needs the whole plugin: with the mirror's copy skip it and print `Drift sanity skipped (reason: no plugin root; /holo:update checks it)`): `python3 "<scripts>/holo_update_check.py" --target . --json` (plus `--other-agents no` when the project has no `AGENTS.md`) produces a JSON dict where every finding-category list is empty (`agents_sync.stale/missing/orphan/asset_orphan = []`, `missing_template = []`, `missing_section = []`, `missing_field = []`, `gitignore_missing_lines = []`, `claude_agents_lang_drift = []`, `missing_l1_directive = []`, `l1_directive_drift = []`, `lang_mirror_drift = []`, `legacy_skip_marker = []`, `decisions_fat_format = []`, `sentinel_layout_drift = []`). Any non-empty list → flag `axis: drift — <category>: <N> findings` with the JSON snippet. Exception: `decisions_fat_format` non-empty when Step 4.5 did not run to completion this round (user declined at Step 1 Q2, or the Step 4.5a precondition stopped it) is expected and does not count as a verify failure, nor does a missing `docs/decisions.md` that Step 1 already reported — note it in the Step 8d wrap-up (one line: `decisions_fat_format: <N> entries remain unmigrated (migration declined/skipped)`); when Step 4.5 did complete, also carry its Step 4.5e migration summary into the wrap-up. This is the script's check mode; this skill never passes `--fix`.
4. **Import sanity**: `python3 -c "import sys; sys.path.insert(0, '<scripts>'); import holo_update_check; import sentinel_parse"` exits 0. Failure → flag `axis: import — <error>`.
5. **External-reference sanity**: for each pruned `decisions.md` entry, grep the repo (excluding `logs/` + `docs/todo_list_archived.md`) for `decisions.md #N` references where `N` is the deleted entry's number; flag any that now point at a non-existent entry. (Compress preserves numbers, so this is empty for compress-only runs; refs left by the prune option "leave dangling refs" are expected flags and do not count as a verify failure.)

Any failure in checks 1–4 → print the failure summary and go directly to the **rollback ask** in 8c without dispatching the 8b sub-agents (their work is moot when the apply phase is structurally broken).

### b. LLM multi-axis verify (parallel sub-agents)

**Scope**: compress-phase entries only. The three axes are defined for compressed entries and mean nothing for deleted ones; prune-phase deletions are covered by 8a check 5.

**Threshold**: dispatch when `compress entries ≥ 5`. Below that, the coordinator runs the three checks inline, serially.

Three sub-agents in parallel, each read-only (no Edits, no Writes). Each brief carries:
- The snapshot dir path (`<snapshot_root>/<...>_compress-ai-context-compress/`).
- The current state of the ai_context + docs files touched this round.
- The compactness contract's four bullets, copied verbatim.
- The tail from §Sub-agent briefs.

**Sub-agent 1 — semantic preservation**: read the snapshot copy of each touched ai_context file + its current state. For each compressed entry, judge: did the compression drop any fact / constraint / decision / rationale that is now reflected in neither (a) the linked docs target nor (b) the surviving compressed body? Flag any drop as `axis: semantic — <file>:<entry-id> dropped: <quote of dropped content>`.

**Sub-agent 2 — information density**: read the current state of the touched ai_context entries. For each compressed entry, judge: is the body over-compressed to the point of losing actionable meaning (e.g. shrunk to "see docs" with no decision summary, or one sentence too abstract to navigate by)? The contract aims at ≤ 5 lines, it does not set a 1-line ceiling — abstracting an entry without landing its rationale in docs is over-compression. Flag: `axis: density — <file>:<entry-id> over-compressed: <reason>`.

**Sub-agent 3 — compactness compliance**: read the current state of the touched ai_context entries against the compactness contract's four bullets + the `§Format` pointer requirement + docs-target existence + section presence. For each compressed entry, judge: (i) does the entry end with a `→ <pointer>` line? (ii) does the pointer target exist? (iii) if the pointer names a section (`→ docs/architecture/<topic>.md §<section>`), does that section exist in the target? Flag: `axis: compliance — <file>:<entry-id> <which-rule-failed>`.

The coordinator aggregates the three reports into a single findings list.

### c. Rollback ask (when any axis flagged or the completion gate failed)

If 8a–8b produced **any** flagged finding (including expected dangling refs from prune option 2 — the user still decides whether to accept them):

Print the consolidated findings list, grouped by axis, then ask via **<ask tool>** — one question, three options:

Question: `<N> verification findings flagged across <M> axes. How to handle?`

1. **Accept — keep changes as-is, warning only (recommended when findings are intentional / minor)** — the round stays landed; flagged findings are echoed in the wrap-up summary as warnings; the user follows up later if needed.
2. **Partial rollback — restore specific entries from snapshot** — wait for the user's per-entry instruction (e.g. "rollback decisions.md #14 + #15"); the coordinator `cp`s the enclosing files of those entries from the snapshot dir back to the working tree, which restores those files entirely (the snapshot holds whole files, not entries). Print which files were restored. Then re-run **8a only** to confirm there is no new structural break; if it passes, proceed to wrap-up; if it fails, surface the failure and let the user decide.
3. **Full rollback — restore all touched files from snapshot** (left out when there is nothing to take back: neither the compress phase nor a migration that failed its check changed a file) — `cp` the entire snapshot dir contents back over the working tree and delete the docs files this round created; the compress phase is reverted. Prune-phase changes (if any) stay landed — they have a separate snapshot. Print `COMPRESS phase fully rolled back from snapshot <path>`. Skip directly to the wrap-up.

**No-findings path**: 8a and 8b both clean and the completion gate passed → print `✓ all verification axes clean` and proceed to wrap-up without an ask.

### d. Wrap-up

```
✓ /compress-ai-context complete.
Prune: <N> pruned / <M> kept / <K> skipped (snapshot: <path>)
Compress: <X> entries compressed across <Y> files (snapshot: <path>)
Completion gate: ✓ no residue (or: ✗ N residual — see Step 7d list)
Verify: <V> axes checked, <F> findings flagged (action: accept / partial rollback <files> / full rollback)
Follow-up todo: T-PRUNE-DANGLING-REFS-<YYYYMMDD> (if any prune case picked option 1)
```

Add the migration lines from 8a check 3 when they apply (the Step 4.5e summary, or the `decisions_fat_format: … remain unmigrated` note).

If the prune phase was a no-op (Step 1 = no, or Step 2 found 0 stale) AND the compress phase found nothing (Step 5 found 0 bloated), print one line `nothing to do — ai_context is within the compactness contract` and stop without snapshots (Step 9 is skipped too — mark its progress entry `completed`).

## Step 9: Commit ask

**Skip the step** (mark its progress entry `completed` + print one line `Step 9 skipped (reason: no on-disk changes)`) when the run produced no on-disk changes — the Step 8d "nothing to do" branch, or Full rollback in Step 8c with nothing landed by the prune or migration phase. A partial rollback still leaves changes landed, so Step 9 runs.

Ask via **<ask tool>** — one question, two options:

Question: `Commit the changes from this round?`

1. **Yes — invoke /commit (recommended)** — hand off to `/commit` with the list of files this round changed: only these, not what else is changed in the tree; it handles staging, split-by-logical-unit, and message style per project convention.
2. **No — leave changes unstaged** — print one line `Changes left in working tree; run /commit when ready.` and stop.

This is the only commit hand-off; no push regardless of the answer.

## Constraints

Only what no step above states:

- **Write scope**: `ai_context/*.md`; `docs/architecture/<topic>.md` (+ `docs/architecture/README.md` Contents when a new doc is created); `docs/decisions.md` (Step 4.5 migration target; Step 5 / 7 landings for decisions-index entries); `docs/todo_list.md` (only when "Auto-prune + create follow-up todo" was picked). Never code, schema, `.gitignore`, `plugin.json`, `templates/`, or `logs/` (snapshots are written there by the helper, not by this skill's edits).
- **Numbering**: `decisions.md` numbers are never validated, fixed, renumbered or reordered here — global append-only numbering is `decisions.md §Format`'s rule. Sole exception: the Step 4.5d gate compares the index and archive `#N` sets, because migration moves entries between the pair; it still never renumbers.
- **The compactness contract is not edited here.** This skill enforces it; changing the rule itself is a separate `/go` change.
- **No other skill, no change log.** The only skill this one invokes is the user-confirmed `/commit` hand-off in Step 9 — never `/go`. It writes no PRE/POST log (`logs/change_logs/` belongs to `/go`). Step 8 verifies this round's touched files only; cross-repo alignment auditing is `/full-review`'s job.
