#!/usr/bin/env bash
# holo hooks: branch banner + language anchors.
#
# Modes (first argument):
#   (none)        SessionStart — branch banner + language line. Fires on
#                 startup / resume / clear / compact, so the language line
#                 is re-injected after a context compaction.
#   --prompt      UserPromptSubmit — language line only, on every prompt.
#   --post-write  PostToolUse (Write|Edit) — after a Markdown file is
#                 written, return a one-line reminder as additionalContext
#                 (the only anchor that lands mid-turn, next to the tool
#                 result). Silent for any other file.
#
# Output contract:
#   [git] branch: <current-branch>            (default mode, always)
#   [lang] content: <X> | conversation: <Y>   (default + --prompt, iff parseable)
#   {"hookSpecificOutput": {...}}             (--post-write, iff parseable
#                                              and the written file is *.md)
#
# Sole graceful-degrade clause: hooks run before the project may have
# been initialised, so this script must never fail-loud or block Claude
# Code. Missing config / missing §Language section / missing fields →
# the language output is silently skipped. Exit code is always 0.

set -u

# Always-exit-0 contract is enforced at the program level, not via
# control flow — any intermediate failure (awk error, missing tool,
# unset variable under set -u) still exits 0 via the trap.
trap 'exit 0' EXIT

mode="${1:-}"
config="${CLAUDE_PROJECT_DIR:-.}/ai_context/skills_config.md"
content=""
conv=""

# Read both axis values from the `## Language` section (everything
# between that header and the next top-level header). The header may
# carry a trailing sentinel marker (`## Language <!-- holo:heading -->`).
read_lang() {
    [ -f "$config" ] || return 0
    local section
    section=$(awk '
        /^## Language([[:space:]]|$)/ { in_section = 1; next }
        /^## / { in_section = 0 }
        in_section { print }
    ' "$config")
    [ -n "$section" ] || return 0
    content=$(printf '%s\n' "$section" | awk '
        /content_language:/ {
            sub(/.*content_language:[[:space:]]*/, "")
            sub(/`.*/, "")
            print
            exit
        }')
    conv=$(printf '%s\n' "$section" | awk '
        /conversation_language:/ {
            sub(/.*conversation_language:[[:space:]]*/, "")
            sub(/`.*/, "")
            print
            exit
        }')
    # Axis values are ISO 639-1 codes or `auto`; keep only the leading
    # run of [A-Za-z-] so the values are safe to embed in JSON and a
    # trailing comment on the line cannot leak into them.
    content=$(printf '%s' "$content" | sed 's/^\([A-Za-z-]*\).*/\1/')
    conv=$(printf '%s' "$conv" | sed 's/^\([A-Za-z-]*\).*/\1/')
}

print_lang_line() {
    if [ -n "$content" ] && [ -n "$conv" ]; then
        printf "[lang] content: %s | conversation: %s\n" "$content" "$conv"
    fi
}

case "$mode" in
    --prompt)
        read_lang
        print_lang_line
        ;;

    --post-write)
        input=$(cat 2>/dev/null)
        file_path=$(printf '%s' "$input" \
            | grep -o '"file_path"[[:space:]]*:[[:space:]]*"[^"]*"' \
            | head -n 1 \
            | sed 's/.*:[[:space:]]*"\(.*\)"$/\1/')
        case "$file_path" in
            *.md) ;;
            *) exit 0 ;;
        esac
        read_lang
        if [ -n "$content" ] && [ -n "$conv" ]; then
            if [ "$conv" = "auto" ]; then
                reply="reply to the user in the language of their last message (conversation_language: auto)"
            else
                reply="reply to the user in conversation_language: $conv"
            fi
            printf '{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "[lang] file written in content_language: %s; %s"}}\n' \
                "$content" "$reply"
        fi
        ;;

    *)
        branch=$(git branch --show-current 2>/dev/null)
        if [ -z "$branch" ]; then
            # `git branch --show-current` is empty for both detached HEAD
            # AND a brand-new repo with no commits. Disambiguate via
            # rev-parse so the banner doesn't mislead users on a fresh
            # `git init`'d project (common for /holo:init's "empty
            # project" path).
            if git rev-parse --verify HEAD >/dev/null 2>&1; then
                branch="(detached HEAD)"
            else
                branch="(no commits yet)"
            fi
        fi
        printf "[git] branch: %s\n" "$branch"
        read_lang
        print_lang_line
        ;;
esac

exit 0
