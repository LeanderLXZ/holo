---
name: update-docs
description: Land conversation narrative into ai_context/ + docs/ files (semantic match → file + section; direct write + opt-in commit). Triggers: /update-docs / update docs / record discussion in ai_context / land discussion into docs.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (patch content written into `ai_context/` + `docs/` files, marker-line removals, the commit message when the opt-in commit runs) uses `content_language`; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / progress-tool entry `content` / candidate file list rendered in chat / final changed-files summary line) uses `conversation_language`. Code identifiers, file paths, field names, frontmatter keys, section headings (`## §6`, `### [T-XXX]`), and structural prefixes (`Step N:`, `PATCH:`, etc.) stay English regardless.

# /update-docs — Land conversation narrative into `ai_context/` + `docs/`

Take what the user just discussed in the session and land it as patches
to the matching `ai_context/` + `docs/` files. The lightweight sibling
of `/go` for **doc-only narrative authoring**, and of `/todo-add` for
**prose content** instead of single todo entries:

- single pass, author and write — no PRE / POST log (`logs/change_logs/`
  belongs to `/go`; these writes are attributable through the git diff),
  no multi-agent review, no fan-out (`/full-review` is the audit path);
- patches are applied directly; the numbered candidate list printed in
  Step 1 is the only pre-write surface;
- after the write it **offers an opt-in commit** of just the files it
  touched (Step 3).

## Progress

Track the steps so the run cannot lose its place:

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 0 ~ Step 3 before starting (`Step N: <title>`, all `pending`); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`.

**<ask tool>**: Claude → `AskUserQuestion` (max 4 questions per call, batch beyond); other runtimes → list questions + options in the response and let the user answer in one pass.

## Step 0: Load skills_config

Read `ai_context/skills_config.md` and apply the contract in its header: file or a required `##` header missing → stop and report what is missing; body `(none)` or empty → skip the related step; a listed path that does not exist → stop and report the drift.

This skill uses: `## Language` (`content_language` for patch content and the commit message, `conversation_language` for everything shown to the user).

## Step 1: Identify candidate files + compose patches

> **Language**: patch text composed here lands in `ai_context/` + `docs/` → `content_language` per `ai_context/skills_config.md §Language`, even though it paraphrases a discussion held in `conversation_language`. Translate the gist; do not carry the discussion's language over. Code identifiers, file paths, field names, section headings (`## Goal`, `### [T-XXX]`, `**Updated**`), and the PROGRESSIVE marker token `_(none yet — delete this marker once content is added)_` stay English.

**What must hold when this run ends**:

- **`ai_context/` is true and complete** for what was discussed (within the `$ARGUMENTS` focus when one is given) — it is the memory every later session starts from: the durable facts are recorded, and any statement the discussion made false is corrected.
- **A fact that lives in both layers changes in both** — the `ai_context/` index file (summary) and its long-form `docs/` source (detail). `ai_context/conventions.md §Cross-File Alignment` (when present) lists further linked files; the recurring pairs are named in the map below. The user is not asked to choose between the members of a pair.
- **An entry whose content did not change is not rewritten** — a pair member that is still accurate stays exactly as it is; no rephrasing because its sibling was touched.
- **The decisions index and archive always move together** under the same `#N`.
- **Authoring rules**: each `ai_context/` file opens with a MAINTENANCE block — follow the one in the file being edited (compact entries — never dropping information to fit, longer detail pushed to the linked `docs/` source, current design only, content unrelated to this edit left alone).

Scan the recent conversation turns for what the user just decided / discussed that should land as narrative. For each candidate point:

1. **Map the topic to its natural home** (semantic match against `ai_context/` + `docs/`):
   - project goal / scope / stakeholders → `ai_context/project_background.md` + the matching `docs/` section if present
   - current state snapshot → `ai_context/handoff.md §Current State` (2-col table)
   - architecture decisions → `ai_context/architecture.md` + `docs/architecture/<topic>.md`
   - durable engineering decisions (the "why") → `ai_context/decisions.md` + `docs/decisions.md` (index line + full archive entry, same `#N`). Entry criterion: only a genuinely contested decision a future reader might re-propose. **Lifecycle check before appending**: overturns an existing `#N` → supersede in place in both files (number stays; a tried-and-reverted approach keeps a half-line `(tried X, reverted, see log)` trace in the archive entry); topic killed with in-conversation evidence → prune from both files (gap stays); otherwise append — do not renumber
   - user-visible requirements → `docs/requirements.md` (long-form) + `ai_context/requirements.md` (summary line)
   - user preferences / taste rules → `ai_context/handoff.md §What The User Cares About`
   - roadmap / next directions → `ai_context/handoff.md §Next Steps` (2-col table)
   - planned-but-unfinished tasks → not this skill; redirect to `/todo-add`

2. **PROGRESSIVE marker.** A target section that currently carries the line `_(none yet — delete this marker once content is added)_` loses that line in the same patch that lands its first content — marker and content never sit side by side.

3. **Out of scope → reject**: print a one-line redirect and skip the candidate.
   - `docs/todo_list.md` / `docs/todo_list_archived.md` → `/todo-add`
   - code, skills, scripts, templates, and any other path outside `ai_context/` + `docs/` → `/go`
   - schema / config (`ai_context/skills_config.md` headers or fields, `.gitignore`, plugin manifest) → `/go` (or `/holo:update --fix` for drift)
   - `logs/change_logs/` / `logs/review_reports/` → owned by `/go` and `/full-review`

4. **Compose the patch** for each accepted candidate — the exact text, in `content_language`, using the field-label / heading conventions of the surrounding file.
   - `decisions.md` append: number = previous max + 1, existing entries are not renumbered; the patch is a pair — a 1–2-line index entry in `ai_context/decisions.md` (statement + `→ docs/decisions.md #N`, within the length limit its MAINTENANCE block sets) + the full entry in `docs/decisions.md` (same number, same theme section). A supersede / prune patch likewise edits both files.
   - requirements: long-form + summary line under matching numbering.
   - `handoff.md` bulleted sections: add bullets in alphabetical / logical order.
   - Appended content: one blank line before the new block.

`$ARGUMENTS`, when given, is a focus filter (file path / section name / topic keyword): narrow the candidates to those matching it and do not broaden beyond the user's stated focus.

**Nothing accepted** (no in-scope topic found, or every candidate rejected) → say in one line that there is nothing to land — the recent conversation has no in-scope narrative for `ai_context/` + `docs/` — and that the user can name the topic explicitly and re-invoke; stop, do not enter Step 2.

Otherwise print a numbered candidate list, one line per patch (rejected candidates included with their redirect), e.g.:

```
1. file: ai_context/handoff.md → section: ## Current State → add: <one-line summary>
2. file: ai_context/decisions.md + docs/decisions.md (pair) → append: §<theme> #<N> <one-line summary>
3. (rejected) file: docs/todo_list.md → redirect to /todo-add
```

## Step 2: Apply patches

> **Language**: the summary line is the first user-facing output after the disk write → `conversation_language` per `ai_context/skills_config.md §Language` (`✓` and file paths stay English).

Apply the composed patches directly (no preview, no confirmation gate):

a. **One `Edit` per patch** — unrelated edits are not batched into a single `replace_all`. `Write` only creates a brand-new file under `ai_context/` or `docs/` (rare — typically a new `docs/architecture/<topic>.md`), and only one of the kinds `ai_context/conventions.md` documents; never a scratch file, never anything outside those two roots.

b. **PROGRESSIVE marker removal.** Look at the literal bytes around the marker in the target file before editing — do not guess — so the section's spacing comes out as the file already does it:
   - marker followed by a blank line → `old_string` covers the marker line **plus that blank line**; `new_string` is the new content ending in `\n\n`;
   - marker followed directly by the next content → `old_string` covers **only the marker line**; `new_string` ends in a single `\n`.

   The wrong pick leaves either two consecutive blank lines or two headings glued together.

c. **Re-read the changed section** when a patch touched more than one surrounding line, to confirm the context still parses as intended — the affected section only, not the whole file.

d. **Print the summary line**: `✓ landed N patches across M files: <comma-separated file list>`.

No other skill is invoked from this step; continue to Step 3.

## Step 3: Commit offer (opt-in)

> **Language**: the ask (question + option labels) and the closing line are user-facing → `conversation_language`; the commit message is disk-bound → `content_language`. `✓`, `git`, file paths and the short SHA stay English.

No branch is checked out (`git branch --show-current` is empty), a merge or cherry-pick is under way (`git status` says so), or git ignores the files (`git check-ignore -q <file>`) → say so instead of asking, and end. Ignores only some of them → leave those out and say so.

**<ask tool>** — "Commit the N changed file(s) now?"

1. **Commit now** — stage and commit just the files this run wrote / created
2. **Don't commit** — leave them in the working tree

**Commit now** → exactly the paths patched / created in Step 2, never `git add -A`. First `git add <files> && git diff --cached --name-only`, in a call of its own. Nothing else listed → `git commit -m '<message>'`; also a file another session staged → `git commit -m '<message>' -- <files>` keeps it out. One-line conventional-commit message in `content_language`, without a `'`, e.g. `docs: land <topic> into ai_context/ + docs/`. No `--amend`, no `--no-verify`, no `--force`, **no push**, and **no `/commit` invocation** — this is a raw `git add` + `git commit`, not a delegation. Print `✓ committed <short-sha> <message>`.

**Don't commit** → say the files are left uncommitted and that `/commit` will persist them.

Either way the skill ends here; it does not start `/go`.
