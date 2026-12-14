---
name: todo-check
description: Render the docs/todo_list.md Index verbatim (trusts the index; no re-parse). Read-only. Triggers: todo-check / what is next / what's on the todo list / what should I do now.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (logs / docs / commit messages / code comments / files written) uses `content_language`; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / progress-tool entry `content` / status lines / strategy declarations / findings rendered in chat) uses `conversation_language`. Code identifiers, file paths, field names, frontmatter keys, and structural prefixes (`Step N:`, `LOG:`, etc.) stay English regardless. When `content_language` ≠ `conversation_language`, prose cells rendered into chat are translated on the fly into `conversation_language`; this is **display-only** — never write the translation back to disk.

# /todo-check — todo_list index display

Read the `## Index (auto-generated; do not hand-edit)` section at the top of `docs/todo_list.md`, render it to the user, and end with "which entry do you want to see?". `$ARGUMENTS` is an optional ID keyword filter (e.g. `schema` shows only entries whose ID contains schema); without it, show everything.

**Read-only**: no file change, no commit, no push. **Trust the index**: it is a deterministic cache that whoever edits `docs/todo_list.md` refreshes with every entry change (rules: the "Index maintenance" section of that file, the single source). So this skill does not parse the body, re-bucket, re-judge or add recommendations.

## Steps

### 1. Read the index

`Read` `docs/todo_list.md` **with `limit=100`** — the index sits at the top and the file can run to many hundreds of lines; reading all of it slows the answer and wastes context. Extract the `## Index (auto-generated; do not hand-edit)` section: everything from that heading up to the next H2 (`## File guide`).

- File missing → warn (`⚠️ docs/todo_list.md missing`) and stop.
- Index heading not found → warn that the top of `docs/todo_list.md` has no index section and that it must first be backfilled per that file's "Index maintenance" section; stop.
- `## File guide` not seen within 100 lines (the index outgrew the window) → re-`Read` the file **without `limit`** and extract from the full text; do not stop.
- All three subtables tagged "_(none)_" → render normally; it simply shows that there are no tasks yet.

### 2. Filter (optional)

With `$ARGUMENTS`: in all three subtables keep the rows whose ID contains the keyword (case-insensitive), drop the rest. A subtable left empty keeps its heading and shows "_(no matching entries)_".

### 3. Render

Print the index section. Keep the markdown table structure (column count, separators, row order).

Which cells are prose and which are structural:

- `content_language` = `conversation_language` → print verbatim.
- They differ → translate the natural-language cells (Title / Brief / Status text / Open decisions / Blocked by / Scope / Ready and similar prose) into `conversation_language` on the fly — display-only.
- Verbatim in either case: task IDs (`T-XXX`), file paths, dates / timestamps, numeric counts (`Importance`, the `(N)` after each bucket heading), bucket headings (`### 🟢 In Progress (N)` / `### 🟡 Next (N)` / `### ⚪ Discussing (N)` — emoji + English label is a structural prefix), table column headers (`ID` / `Title` / `Brief` / `Updated` / etc.), and inline `` `code` `` spans.
- Summary row (`**Total**: N — 🟢 In Progress 0 ｜ 🟡 Next 0 ｜ ⚪ Discussing 1`): translate only the word `Total`, when `conversation_language` has a natural rendering; bucket labels + numbers stay.

**Skip the blockquote right after the `## Index ...` heading** (the consecutive `>` lines) — it is guidance for the maintainer and noise for the reader. Everything after it renders normally.

When filtered, append `(filtered by keyword "<keyword>")` after the summary row — wrapper text in `conversation_language`, the keyword exactly as typed.

### 4. Ask + stop

Close with one line asking which entry the user wants to see, in `conversation_language` (a user-facing prompt). English baseline:

```
Which entry do you want to see? Tell me the ID (e.g. `T-XXX`), or say something else.
```

The `T-XXX` placeholder and the inline `` `code` `` formatting stay verbatim.

Then **stop** and wait for the reply — do not start `/go` or any other work.
