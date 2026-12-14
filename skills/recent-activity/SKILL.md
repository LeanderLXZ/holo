---
name: recent-activity
description: Reverse-chronological timeline of the latest N project actions (git commits + change logs + todo updates). Triggers: what's been happening lately / recent-activity / recent changes / show the timeline / latest N actions.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (logs / docs / commit messages / code comments / files written) uses `content_language`; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / progress-tool entry `content` / status lines / strategy declarations / findings rendered in chat) uses `conversation_language`. Code identifiers, file paths, field names, frontmatter keys, and structural prefixes (`Step N:`, `LOG:`, etc.) stay English regardless.

# /recent-activity — Reverse-chronological timeline of latest N project actions

Merge the most recent N "actions" in the project into one block view, newest first. Each entry carries its timestamp and its body (commit body / change-log head), so the reader sees directly what was done, changed, deleted or rolled back. Three sources, all anchored in `ai_context/skills_config.md ## Activity sources`:

1. **git commits** (current branch `HEAD`, no merges, no cross-branch aggregation; with commit body)
2. **change logs** (markdown files under `## Activity sources.Change logs.Path` whose filename matches `## Activity sources.Change logs.Filename time pattern`; with the head of the file body)
3. **todo entries** (the field named at `## Activity sources.TODO list.Per-entry updated-time field` of each entry in the file at `## Activity sources.TODO list.Path`; title only)

**Read-only**: no `git checkout` / `merge` / `push` / `fetch` / `commit`, no change to the todo list or the change logs, no external API call. It lists facts — no recommended actions or commentary at the end; the user decides what to do with them.

## Step 0: Load skills config

Read `ai_context/skills_config.md`. The file, either section below, or any path they declare missing → stop and report what is missing (point to the plugin template for the expected shape).

This skill uses: `## Timezone` (command template — parses filename timestamps and renders times with timezone), `## Activity sources` (change-log path + filename time pattern, todo-list path + updated-time field label).

## Step 1: Parse $ARGUMENTS

Whitespace-split tokens, in any order:

| Token shape | Meaning |
|---|---|
| Plain integer / `N=<int>` | Take the most recent N entries (default 10) |
| `commits` / `logs` / `todo` | Source filter (stackable, several = OR) |

Defaults: N = 10, all sources.

Any other token → say it is not recognized, list the allowed ones (integer / `N=<int>` / `commits` / `logs` / `todo`), and stop. There is no time-window argument (`24h` / `since=...`): for time filtering point the user to `git log --since`, or to `/branch-inventory` for commit times.

**N is the merged total**, not a per-source quota: each source is oversampled to `3*N`, and the reverse sort after merging takes the top N even when one source dominates.

## Step 2: Collect git commits (when the source set includes commits)

```
git log -n <3*N> --no-merges --pretty=format:'==REC==%n%cI%n%h%n%s%n--BODY--%n%b' HEAD
```

Split on `==REC==`. Per record: line 1 `%cI` (ISO timestamp with timezone), line 2 `%h` (short sha), line 3 `%s` (subject), line 4 the `--BODY--` separator, line 5 up to the next `==REC==` is `%b` (commit body — possibly multiline, possibly empty).

**Body rendering**:
- Empty body → `(no body)`
- Non-empty → **the first 25 lines** verbatim; longer → append `(… body truncated, run git show <sha> for full content)`
- Do not escape backticks / pipes / markdown markers — the output is a block view, not a table, so the body embeds as-is

## Step 3: Collect change logs (when the source set includes logs)

```
ls -1 <change_logs_path>/*.md | sort -r | head -n <3*N>
```

**Build an index only** — this pass opens no file, so logs that Step 5 trims away are never read. Parse the timestamp out of each filename (e.g. `2026-04-30_134108_skills_polish.md` → `2026-04-30T13:41:08`, joined with the timezone from `## Timezone`) and record `(timestamp, filename, slug)`; slug = the filename minus the time prefix and the `.md` suffix, underscores turned into spaces.

**Deferred body read** — after Step 5's merge + trim, only for the `log` entries that survive:
- `Read <change_logs_path>/<filename>` with `limit: 40` (enough for the head sections)
- Render **the first 25 lines** (H1 / H2 headings and head-section content included); longer → append `(… log truncated, see <filename>)`
- File missing or unreadable → that entry's body is `(log read failure: <error>)`; do not stop

## Step 4: Collect todo updates (when the source set includes todo)

`Read` `<todo_list_path>` in full — no `limit`; every entry body has to be scanned, however long the file is.

Split into `### [T-XXX]` blocks (the brackets need escaping in a pattern). In each block find the one line whose label is exactly the configured updated-time field (typically `**Updated**`):

```
<configured field label>: YYYY-MM-DD HH:MM <TZ>
```

**An entry without this field is skipped** — it was never touched through `/todo-add` and does not count as a recent action.

Sort by timestamp DESC, take the top `3*N`, record `(timestamp, T-XXX, first line of the title)`. **The entry body is not expanded** (context / change manifest / state are not read) — for detail the user opens `docs/todo_list.md#T-XXX`.

## Step 5: Merge + reverse-sort + take top N

Merge the Step 2 / 3 / 4 results, sort by timestamp **DESC**, trim to N. Then read the bodies of the surviving `log` entries (Step 3, deferred read).

Pre-merge total > N → end the output with `(… more earlier actions not listed; use N=<larger> to see more)`.

## Step 6: Output (block view)

A short header, then one block per entry separated by `---`. Ordinals 1..N are the post-merge reverse position; timestamps are always ISO 8601 with timezone. Shape:

```
## /recent-activity — latest N

- N: <N>
- Sources: <commits / logs / todo, the ones actually enabled>
- Actual count: <merged total> (git=<N1>, log=<N2>, todo=<N3>)

---

### 1. <Timestamp> · git · `<sha>`

**<commit subject>**

<commit body per Step 2>

---

### 2. <Timestamp> · log · [<filename>](<change_logs_path>/<filename>)

**<filename slug>**

<first 25 lines of the change-log head, markdown verbatim>

---

### 3. <Timestamp> · todo · [T-XXX](docs/todo_list.md#T-XXX)

**<title first line (truncated ≤ 60 chars)>**

(todo entries expand title only; for detail open docs/todo_list.md#T-XXX)

---
```
