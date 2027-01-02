---
name: todo-add
description: Add a just-decided item to docs/todo_list.md (semantic match → update or create + Index refresh; direct write + opt-in commit). Triggers: add to todo / register todo / todo-add / put it in next / put it in discussing / update todo.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (the todo entry inserted into `docs/todo_list.md`, the `## Index` refresh, the `**Updated**` field, the commit message when the opt-in commit runs) uses `content_language`; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / progress-tool entry `content` / wrap-up status line) uses `conversation_language`. Code identifiers, file paths, field names, frontmatter keys, and structural prefixes (`Step N:`, `T-XXX`, `### [T-XXX]`, segment headings like `## Next`) stay English regardless.

# /todo-add — Add session discussion result to todo_list

Add an item just discussed / decided in the current session to `docs/todo_list.md`: **an
existing entry that covers it is updated** (and moved to another segment when needed);
**otherwise a new entry is created**. `$ARGUMENTS` may name the target segment. The entry is
written directly — no preview, no confirmation gate — and the skill then **offers an opt-in
commit** of just `docs/todo_list.md` (Step 7).

**The `## File guide` of the project's `docs/todo_list.md` owns the entry format** — field
labels, which fields each segment requires, and the Index refresh rules ("Index
maintenance"). This skill follows it and adds only the rules stated below.

## Progress

Track the steps so the run cannot lose its place:

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 1 ~ Step 7 before starting (`Step N: <title>`, all `pending`); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`.

**<ask tool>**: Claude → `AskUserQuestion` (max 4 questions per call, batch beyond); other runtimes → list questions + options in the response and let the user answer in one pass.

## Step 1: Parse $ARGUMENTS (target segment)

| Value | Target segment |
|---|---|
| Not passed / `next` / `next-step` | `## Next` |
| `discuss` / `discussing` | `## Discussing (Undecided)` |
| `executing` / `in-progress` | `## In Progress` (single slot — see Step 5; the explicit argument is the user saying the task has started) |

Any other value → say the segment `<val>` is not recognized, list the allowed ones (Next /
Discussing / In Progress), and stop.

When `$ARGUMENTS` is not passed: UPDATE mode defaults to the entry's existing segment; CREATE
mode defaults to "Next".

## Step 2: Lock the item to register

From the last few turns of the current session, grab the "item" to register — typically the
specific problem + conclusion + trigger that the user just decided / discussed.

When information is insufficient (missing motivation / status / trigger chain /
change-direction) **ask the user to fill the gap** — "Which discussion is being registered?
Add a sentence or two of key background / trigger / desired outcome." Do not guess, do not
stitch on the user's behalf.

## Step 3: Decide UPDATE vs CREATE

**UPDATE takes priority over CREATE**: one topic kept in one entry is what keeps the list
usable.

Collect the existing entries from both paths declared in `ai_context/skills_config.md` —
`## Activity sources.TODO list.Path` (live) and `## Activity sources.Archived TODO list.Path`
(archive):
`grep -hoE 'T-[A-Z0-9-]+' <todo_list_path> <archived_todo_list_path> | sort -u`
gives the ID set. Read the titles + context of the existing entries and do a **semantic
match** — by content intent, not by literal ID — against the item to register.

- **UPDATE mode**: a matching entry exists → record its `T-XXX`, its segment and its current
  content (the baseline for the Step 4 merge). More than one suspected match → **<ask tool>**,
  one question, each suspected match as an option (label `Update T-AAA: <title>` /
  `Update T-BBB: <title>`, max 3 matches) plus a final `Create new entry instead` option. Do
  not decide for the user.
- **CREATE mode**: no match → distill a new `T-XXX` slug from the content intent (short
  English code, all uppercase + hyphens) that does not collide with the ID set; rename on
  collision.

Segment in UPDATE mode:

- `$ARGUMENTS` names a segment → obey, also when that moves the entry across segments
- `$ARGUMENTS` not passed → keep the existing segment; but when this round's discussion
  **strongly implies** a segment change (typical: a Discussing entry was just decided → Next;
  a Next entry has had `/go` started → In Progress), apply the implied move directly (subject
  to the **In Progress** single-slot guard in Step 5) and report it in the Step 6 wrap-up.

## Step 4: Compose entry draft / merged entry

> **Language**: the entry composed here lands in `docs/todo_list.md` → `content_language` per `ai_context/skills_config.md §Language`, even though it paraphrases a discussion held in `conversation_language`. Translate the gist; do not carry the discussion's language over. Field labels, `### [T-XXX]`, segment headings, code identifiers and file paths stay English.

**Field schema**: read the `## File guide` of `docs/todo_list.md` (its what-to-record and
how-to-update-entries parts; their sub-heading titles may be localized) and use its field
labels, field order, and required / optional fields for the target segment. Match the shape
of the existing entries: `### [T-XXX] short title` heading (title in `content_language`),
fields as `**Label**`. When File guide labels and existing entries disagree, new entries use
the File guide's labels and an UPDATE leaves the labels of untouched fields as they are. A
file without a File guide (older layout) → follow the labels of its existing entries; with
neither, use Context / Requirements / Solution details / Change manifest / Done criteria /
Deps / Updated (Next) and Context / Open decisions / Updated (Discussing).

Rules this skill adds:

- **Updated-time field** — label per `ai_context/skills_config.md ## Activity sources.TODO list.Per-entry updated-time field`
  (typically `**Updated**`); value `YYYY-MM-DD HH:MM` + timezone abbreviation per
  `## Timezone`. **Always set to the current moment** — on CREATE and on every UPDATE,
  same-segment edits included. An existing entry that lacks the field gets it in the same
  pass.
- **CREATE** → the full entry, every field the File guide requires for the target segment. A
  `Next` entry's Change manifest is complete (file paths / line numbers / change points) — it
  is the single source for the later implementation, so no gaps. `Discussing` open decisions
  are a numbered list, 1–2 sentences each. An `In Progress` entry carries the File guide's
  task-start fields (start time + current state).
- **UPDATE** → the existing entry is the baseline; merge this round's new information into
  it. Fields that did not change stay exactly as they are — no rephrasing. On a segment
  change, add whatever the **target segment** requires and the entry lacks (e.g. Discussing →
  Next needs the complete Change manifest).

## Step 5: Write to todo_list.md

Write the composed result directly (no preview, no confirmation gate).

**In Progress is a single slot** — it applies to CREATE and to a cross-segment move alike:
before writing, count the existing `### \[T-` headings in that segment; non-zero → **do not
write**; tell the user the segment is occupied and that the current task must be committed or
moved back to Next before a new one starts.

**CREATE**: append the entry under its `### [T-XXX] short title` heading to the **end** of the
target segment (`## In Progress` / `## Next` / `## Discussing (Undecided)`). Order inside a
segment is the user's priority, so a new entry goes to the tail unless the user said "insert at
the front". Entries are separated by `---`, as the existing ones are.

**UPDATE**:

- **Same segment** → replace the whole `### [T-XXX]` block (all its fields, up to the next
  `### [T-` or the segment end) with the new version. Other segments are untouched.
- **Cross-segment move** → delete the whole block from the original segment (with any now
  redundant `---` separator) and append it to the end of the target segment as in CREATE.

**Index refresh**: for every segment that changed, refresh the matching sub-table rows + the
summary row of the top-of-file `## Index (auto-generated; do not hand-edit)` section, per the
column and inference rules in `docs/todo_list.md` "## File guide → Index maintenance". That
section is the single source; this skill does not restate it.

## Step 6: Wrap-up report

> **Language**: first user-facing output after the disk write → `conversation_language` (`✓`, `T-XXX` and segment names stay English).

One line for what happened, e.g. `✓ registered T-XXX into "<segment>"` (CREATE) /
`✓ updated T-XXX ("<segment>")` (same-segment UPDATE) /
`✓ updated T-XXX and moved (<original segment> → <new segment>)` (cross-segment, including an
implied move from Step 3) — then the Index change: affected sub-table row counts X → Y and the
summary total N → N'.

## Step 7: Commit offer (opt-in)

> **Language**: the ask (question + option labels) and the closing line are user-facing → `conversation_language`; the commit message is disk-bound → `content_language`. `✓`, `git`, `docs(todo)`, file paths and the short SHA stay English.

No branch is checked out (`git branch --show-current` is empty), a merge or cherry-pick is
under way (`git status` says so), or git ignores the file
(`git check-ignore -q docs/todo_list.md`) → say so instead of asking, and end.

**<ask tool>** — "Commit `docs/todo_list.md` now?"

1. **Commit now** — stage and commit just `docs/todo_list.md`
2. **Don't commit** — leave it in the working tree

**Commit now** → this one path only, never `git add -A`. First
`git add docs/todo_list.md && git diff --cached --name-only`, in a call of its own. Nothing else
listed → `git commit -m '<message>'`; also a file another session staged →
`git commit -m '<message>' -- docs/todo_list.md` keeps it out. One-line conventional-commit message in `content_language`, without a `'`: `docs(todo): add T-XXX <title>` (CREATE) /
`docs(todo): update T-XXX` (same-segment) / `docs(todo): move T-XXX to <segment>`
(cross-segment). No `--amend`, no `--no-verify`, no `--force`, **no push**, and **no `/commit`
invocation** — this is a raw `git add` + `git commit`, not a delegation. Print
`✓ committed <short-sha> <message>`.

**Don't commit** → say the file is left uncommitted and that `/commit` or `/go` will persist
it.

Either way the skill ends here; it does not start `/go`.
