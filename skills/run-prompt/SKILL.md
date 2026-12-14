---
name: run-prompt
description: Load a prompt file (path or fuzzy-matched stem) and execute its body as the current task. Read-only resolution. Triggers: run prompt / run-prompt <name> / run <prompt> / load <prompt>.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (logs / docs / commit messages / code comments / files written) uses `content_language`; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / progress-tool entry `content` / status lines / strategy declarations / findings rendered in chat) uses `conversation_language`. Code identifiers, file paths, field names, frontmatter keys, and structural prefixes (`Step N:`, `LOG:`, etc.) stay English regardless.

# /run-prompt — Run a specified prompt file

Execute the contents of the specified prompt file as the current task. Equivalent to pasting the prompt file into the chat box as a user message, minus the copy-paste, plus fuzzy matching on the filename.

Every "stop" below reports the cause to the user in `conversation_language` (paths and config keys stay verbatim).

## Step 0: Parse $ARGUMENTS

`$ARGUMENTS` must be non-empty. Missing → stop: say `/run-prompt` needs a prompt file path or name, and show both forms (`/run-prompt ./prompts/<category>/<prompt-name>.md` or `/run-prompt <prompt-name>`).

Argument form, checked in this order:

- **Path form**: starts with `/`, `./`, `../`, or contains `/` → a relative / absolute path
- **Name form**: plain filename stem (no `/`, with or without `.md`) → fuzzy-match key

## Step 1: Resolve to a single prompt file

**Path form**: `Read` that path. File missing → stop: the argument resolved to path `<arg>` but the file does not exist.

**Name form**:

- Take `<prompt_sources_path>` from `ai_context/skills_config.md ## Activity sources.Prompt sources.Path`. Value `(none)` → stop: name form needs a configured prompt-sources directory; either rerun with an explicit path or set that field.
- Strip any `.md` suffix to get the stem, then search the whole tree: `find <prompt_sources_path> -type f \( -name '<stem>' -o -name '<stem>.md' \)`
  - **0 matches** → stop: no file named `<stem>` under `<prompt_sources_path>`; run `find <prompt_sources_path> -maxdepth 2 -type f -name '*.md'` and list the candidates so the user can check the name
  - **1 match** → use that file
  - **≥ 2 matches** → stop: list every matching full path and ask the user to rerun with the full path

## Step 2: Extract prompt body

- **The file contains exactly one outer fenced code block** (``` plus an optional language marker such as `text` / `markdown`, then a matching closing ```) — the "ready-to-use prompt" wrapper format → the prompt body is the **inner content** of that block, fence lines excluded
- **Otherwise** (no fence / several fence pairs / unmatched fence) → the whole file body is the prompt body

## Step 3: Print resolution summary + take over execution

Print one line: `running prompt: <path relative to working dir>` (the user confirms the resolution at a glance).

Then **treat the prompt body as the user instruction for this turn** and start work per its guidance.

**Input field completion**:

- Some prompts end with a "user-supplied input" list (shape: `<input-path>` / `<name>` / `<option>` / other notes)
- The prompt ends with such a list **and** `$ARGUMENTS` is only the prompt selector → **list the fields to fill + one example format line and wait for the user's reply before proceeding**; do not infer values or fall back to defaults
- `$ARGUMENTS` already carries input beyond the selector (shape: `/run-prompt <prompt-name> <field>=<value> <field>=<value>`) → substitute into the matching fields and execute directly

## Constraints

- **The prompt file is never modified** — this skill reads and executes prompt content, it does not write back to the file
- **No recursive `/run-prompt`** — a loaded prompt does not invoke `/run-prompt` on another file; a flow that needs to branch into another prompt does it through explicit steps (read + follow), not nested triggering
- **No commit / no push / no git state change** by this skill itself — its work ends at "load and execute per the prompt"; git actions happen only when the prompt explicitly requires them, under that prompt's own rules
- **The prompt's own safety / scope boundaries hold** (e.g. "do not write into `<output-dir>`") — being called through `/run-prompt` is no exemption
