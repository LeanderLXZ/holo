# <project-name> — Agent Entry Point <!-- holo:heading -->

<!-- holo:section start -->
This file is auto-loaded by coding agents at session start. Keep it short —
detailed context lives in `ai_context/`, not here.

> **Plugin-managed sections (sentinel contract).** Headings carrying
> `<!-- holo:heading -->` and bodies wrapped in
> `<!-- holo:section start --> ... <!-- holo:section end -->` are
> plugin canonical content. On plugin upgrade (`/holo:update`), these
> regions are refilled from the new plugin template via extract-and-
> reformat smart-merge — user content (gaps between sentinels) is
> preserved; plugin canonical content (inside sentinels) follows the
> new template. **No opt-out**: deleting a marker does not detach a
> section — the next `/holo:update` re-aligns sentinel structure via
> extract-and-reformat smart-merge (per `ai_context/decisions.md`
> §Skill Implementation #18). Consumers needing a permanently
> customized body fork the plugin. See
> `docs/architecture/section-version-sentinel.md` for the full design.
>
> **Edits inside `<!-- holo:section start/end -->` are overwritten on
> the next `/holo:update`.** Project-specific additions must go in the
> gap between `<!-- holo:section end -->` and the next sentinel-start
> / heading-sentinel.
<!-- holo:section end -->

## Language <!-- holo:heading -->

<!-- holo:section start -->
Applies to **every** turn, not just the first. Code identifiers and
field names stay English regardless.
<!-- holo:section end -->

- `content_language: en` — disk-bound output (docs / logs / commits /
  skill output / new code comments)
- `conversation_language: auto` — AI ↔ user turns

## Answer vs. Act <!-- holo:heading -->

<!-- holo:section start -->
Applies to **every** turn. Decide from the user's **latest message**:

- **A question** (why / whether / what would happen) → answer, then
  stop: the answer is the whole task. Read-only lookups are fine. If
  the answer opens up something to do, close with one line — what it
  would change, how long it takes, what it affects — and leave the
  decision to the user. Unsure whether it is a question or a request →
  treat it as a question.
- **A request** (do / change / continue; "can you change X?" counts) →
  carry it out without re-confirming it (a skill's own asks still
  apply).

Acting means editing files, changing git state (commits included), or
starting jobs and runs (validation runs included). Consent covers what
it names: "first list X" covers the listing only, an earlier yes does
not carry past a later question, and a leaning inside a question ("but
the parameters didn't change?") is not an instruction.
<!-- holo:section end -->

## Session Start: Read ai_context/ Once <!-- holo:heading -->

<!-- holo:section start -->
At the beginning of **every new session**, read the entire `ai_context/`
folder in the order specified by `ai_context/instructions.md`:

1. `instructions.md`
2. `project_background.md`
3. `requirements.md`
4. `architecture.md`
5. `conventions.md`
6. `decisions.md`
7. `handoff.md`

After finishing, **stop and wait for the user's instruction.** Do not
start modifying code, schemas, or docs on your own initiative.

This applies to the main session. A dispatched sub-agent skips the full
read and loads only the `ai_context/` files its brief names.
<!-- holo:section end -->

## What Not To Load By Default <!-- holo:heading -->

<!-- holo:section start -->
See `ai_context/instructions.md` §Read Scope for the project-specific
list.

General rule: avoid scanning large raw inputs, full conversation
histories, full log directories, generated artifacts, databases, vector
stores, and indexes unless the task explicitly requires them.
<!-- holo:section end -->

## Acting vs. Loading <!-- holo:heading -->

<!-- holo:section start -->
Reading `ai_context/` is context loading, not a task brief. Only act on
explicit user requests. If something looks off while reading, note it
and wait — do not fix proactively.
<!-- holo:section end -->

## Dilution Self-Check <!-- holo:heading -->

<!-- holo:section start -->
Before any edit, commit, or run: which sentence in the user's latest
message asks for it? If you cannot quote one → do not act (see
§Answer vs. Act).

Long sessions cause silent forgetting. Before editing code, schema, or
docs — and after any task-type switch — pause and answer:

1. **Scope check**: Am I doing exactly what the user asked, or am I
   expanding into proactive refactor / "while I'm here" fixes? If
   expanding → stop and ask first.
2. **Right layer**: Does the file I'm about to edit sit in the right
   module / layer for this concern? If unsure → re-read
   `ai_context/architecture.md`.
3. **Alignment check**: Before closing a change set, consult the
   Cross-File Alignment table in `ai_context/conventions.md` — did I
   update every downstream file?

If any answer is "I don't remember" or "I'm guessing" → re-read the
relevant `ai_context/` file before proceeding.
<!-- holo:section end -->

## Delegation <!-- holo:heading -->

<!-- holo:section start -->
When you hand work to a sub-agent or sub-task and the runtime lets you
choose its model or reasoning effort, match them to the work.
**Never above your own**, on either axis — inherit, or go lower. A
parameter left unset inherits; leave it unset when you cannot tell your
own setting.

- Mechanical work (residue greps, inventories, running a known command
  and reporting the result) → smallest model, low effort.
- Well-specified routine edits with clear acceptance → one model tier
  down.
- Judgment (design, correctness / concurrency / security review,
  root-cause debugging, merging user content, anything irreversible)
  → inherit your own model and effort.

When unsure which line fits, inherit. Do not downshift where a wrong
answer would go unnoticed. If a cheaper agent's result looks shaky,
redo it one model tier up — at most your own — instead of retrying at
the same tier; past that, do it yourself.
<!-- holo:section end -->

## Sync with CLAUDE.md <!-- holo:heading -->

<!-- holo:section start -->
This file and `CLAUDE.md` are kept **identical** except for the title
line ("Agent Entry Point" vs. "Claude Entry Point"). Any change to one
MUST be mirrored to the other in the same commit.
<!-- holo:section end -->
