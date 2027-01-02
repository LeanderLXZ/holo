---
name: save-chat
description: Save the current AI conversation (or a user-specified slice) to logs/chats/ as self-contained HTML — script renders the verbatim transcript, AI writes a summary header. Triggers: save chat / save-chat / save this conversation.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (the summary fragment the AI authors, the HTML written into `logs/chats/`, the commit message when the opt-in commit runs) uses `content_language`; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / progress-tool entry `content` / the located-file confirmation line / final status line) uses `conversation_language`. The transcript body is rendered **verbatim from the session record** — it is NOT translated, it stays in whatever language each turn was originally written. Code identifiers, file paths, field names, frontmatter keys, CLI flags, and structural prefixes (`Step N:`, `--from`, etc.) stay English regardless.

# /save-chat — Save the conversation to `logs/chats/` as HTML

Save the current session's AI ↔ user conversation (or a user-specified slice) into
`logs/chats/` as one HTML file: an **AI-authored summary header** (key topics / decisions,
tables, bullets, optional inline-SVG diagram) above the **verbatim transcript**. After the
write the skill **offers an opt-in commit** of just the new file (Step 5).

What holds throughout:

- **The transcript is rendered by the bundled script** straight from the session record on
  disk — never typed or paraphrased by the model. The summary is the only content you
  author, so cost stays flat however long the conversation is and the log cannot drift from
  what was actually said. The one exception is the Step 1 **degrade** path (no reachable
  transcript), which is hand-authored and says so.
- **Self-contained output** — a single HTML file with inline CSS only; no external JS / CSS /
  CDN, so it opens offline anywhere.
- **Nothing else is touched** — the skill only creates a new file under `logs/chats/`; it
  never edits earlier chat logs, code, docs, or `ai_context/`.

## Progress

Track the steps so the run cannot lose its place:

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 0 ~ Step 5 before starting (`Step N: <title>`, all `pending`); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`.

**<ask tool>**: Claude → `AskUserQuestion` (max 4 questions per call, batch beyond); other runtimes → list questions + options in the response and let the user answer in one pass.

**<script>**: the bundled renderer `${CLAUDE_PLUGIN_ROOT}/skills/save-chat/scripts/transcript_to_html.py` (run with `python3`). When `${CLAUDE_PLUGIN_ROOT}` is unset, use `scripts/transcript_to_html.py` next to this file.

**<ai>**: the runtime you run in — `claude` under Claude Code, `codex` under Codex, its own short name for any other. The script knows where Claude Code and Codex keep their transcripts; for any other value it ends with a locate error (Step 1, Degrade).

## Step 0: Load skills_config

Read `ai_context/skills_config.md` and apply the contract in its header: file or a required `##` header missing → stop and report what is missing; body `(none)` or empty → skip the related step; a listed path that does not exist → stop and report the drift.

This skill uses: `## Timezone` (filename timestamp — run its `Command template`; when missing or failing use the fallback that section declares, `date '+%Y-%m-%d_%H%M%S'`), `## Language` (`content_language` for the summary and the commit message, `conversation_language` for everything shown to the user).

The output directory is `logs/chats/` — next to the change-log directory under `logs/` (`## Activity sources.Change logs.Path` parent). The script creates it; it has no config section of its own.

## Step 1: Resolve scope + locate the transcript

**Scope** (from `$ARGUMENTS`):

- empty → the whole current session
- `last N` → the last N turns
- a range (`#5-#20`, `5..20`, `from 5 to 20`) → that turn range
- a semantic slice ("the part about X") → a **single contiguous** turn range (found via `--list` below); when the topic is scattered, take the enclosing range and note the widening in the wrap-up

**Locate** the transcript by running the `<script>` once with `--list` (prints `index | role | preview` per turn, and the resolved file name on stderr):

```
python3 <script> --ai <ai> --list
```

The script resolves the file through the session id in the environment: `$CLAUDE_CODE_SESSION_ID` (→ `~/.claude/projects/<dir>/<id>.jsonl`), for `codex` `$CODEX_THREAD_ID` (→ `~/.codex/sessions/<date>/rollout-<time>-<id>.jsonl`). Without one it falls back to the newest transcript whose `cwd` matches the current directory. Use the output to (a) confirm the right session was picked and (b) map a `last N` / semantic scope to concrete `--from` / `--to` indices.

- **Ask only when the resolution is ambiguous** — the session id was unset and the fallback matched more than the obvious file, or the `--list` preview clearly is not this conversation. Then **<ask tool>**: proceed with the located file, or supply an explicit `--transcript <path>`. When the env var resolved a single matching file, do not ask.
- **Degrade**: the script exits with a locate error and no `--transcript` can be supplied (a runtime other than Claude Code and Codex / no on-disk transcript / history compacted away) → author the HTML by hand from context: read `template.html`, fill `{{SUMMARY}}` + `{{TRANSCRIPT}}` yourself (user / assistant text only, tool calls omitted), write to `logs/chats/<timestamp>_<ai>_<slug>.html`. Note the degrade in the wrap-up.

## Step 2: Author the summary fragment

> **Language**: the summary fragment lands inside the HTML → `content_language` per `ai_context/skills_config.md §Language`, even though it summarizes a conversation held in `conversation_language`. Code identifiers / file paths stay English. The transcript body is not authored here.

Write a **concise**, high-signal HTML fragment covering the core of the conversation:

- A short lead paragraph (what this conversation was about).
- A **key topics / decisions** `<table>` and/or `<ul>` bullets (decisions made, open questions, files touched).
- Optionally a small **inline `<svg>`** diagram when it genuinely clarifies (timeline / flow) — lightweight, and no external JS / CSS reference (no mermaid / CDN).

Use only tags the template styles: `h2` / `h3` / `p` / `ul` / `ol` / `li` / `table` / `code` / `strong` / `a` / inline `svg`. Write the fragment to a temp file, e.g. `${TMPDIR:-/tmp}/save-chat-summary.html`.

## Step 3: Render via the script

Compute the filename timestamp per `## Timezone` (Step 0). Pick:

- `--ai` = `<ai>`, as in Step 1
- `--slug` = a short kebab-case English topic distilled from the conversation
- `--title` / `--kicker` = a human title for the header (`content_language`), in single quotes and without a `'`: in double quotes the shell runs what stands in backticks

Run:

```
python3 <script> \
  --ai <ai> --slug <slug> --title '<title>' \
  --timestamp <YYYY-MM-DD_HHMMSS> \
  --summary-file ${TMPDIR:-/tmp}/save-chat-summary.html \
  [--from <i>] [--to <j>]
```

The script writes `logs/chats/<timestamp>_<ai>_<slug>.html` (creating `logs/chats/` when needed) and prints the path to stdout. It keeps only genuine user / assistant **text** turns — tool calls, tool results, thinking, `isMeta` injections, and sub-agent sidechains are dropped.

## Step 4: Verify + report

- Confirm the output file exists and is non-trivial (`wc -c`). A body that looks empty, or the wrong session captured → stop and report instead of committing a bad log.
- Print one line — the first user-facing output after the disk write, so the surrounding prose is in `conversation_language`: `✓ saved logs/chats/<file> (<N> turns<, range i–j if a subset>)`.

## Step 5: Commit offer (opt-in)

> **Language**: the ask (question + option labels) and the closing line are user-facing → `conversation_language`; the commit message is disk-bound → `content_language`. `✓`, `git`, `docs(chats)`, file paths and the short SHA stay English.

No branch is checked out (`git branch --show-current` is empty), a merge or cherry-pick is under way (`git status` says so), or git ignores the file (`git check-ignore -q <file>`) → say so instead of asking, and end.

**<ask tool>** — "Commit `logs/chats/<file>` now?"

1. **Commit now** — stage and commit just the new HTML file
2. **Don't commit** — leave it in the working tree

**Commit now** → this one path only, never `git add -A`. First `git add <file> && git diff --cached --name-only`, in a call of its own. Nothing else listed → `git commit -m '<message>'`; also a file another session staged → `git commit -m '<message>' -- <file>` keeps it out. One-line conventional-commit message in `content_language`, without a `'`, e.g. `docs(chats): log <slug>`. No `--amend`, no `--no-verify`, no `--force`, **no push**, and **no `/commit` invocation** — this is a raw `git add` + `git commit`, not a delegation. Print `✓ committed <short-sha> <message>`.

**Don't commit** → say the file is left uncommitted and that `/commit` will persist it.

Either way the skill ends here; it does not start `/go`.
