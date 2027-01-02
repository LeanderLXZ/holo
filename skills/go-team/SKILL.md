---
name: go-team
description: >-
  Land one change with independent subscription planning and final review. Triggers: /go-team or an explicit request to implement with multi-model planning and review.
---

> **Language**: per `ai_context/skills_config.md §Language`. Use `conversation_language` for user-facing text and `content_language` for disk-bound output. Identifiers and prefixes stay English.

# /go-team

## Progress

Read [the sibling /go](../go/SKILL.md) in full. Follow its seven steps
once for this request and `$ARGUMENTS`, with the overrides below. Keep
one work-location choice, GO log, implementation and commit. Follow
/go's config contract and language anchors. Never invoke /plan-team itself.
Re-read both skills and PRE after compaction. Only an explicit team
request starts subscription sessions.

## Step 0: Scope

Resolve `runner` to the absolute sibling `../plan-team/scripts/holo_team.py`
next to this skill (under `${CLAUDE_PLUGIN_ROOT}/skills` or `.agents/skills`).
Run Python 3.10+ in the selected project root.
Use all eligible signed-in clients by default (Claude Code, Codex,
Gemini via AGY). No keys or API fallback. Clients can see the actual
tree including untracked files and research public sources.

Apply user limits before any call and throughout, including delegates.
Use `--only` with space-separated IDs (`claude`, `codex`, `gemini`).
For example, `--only claude codex --no-web` keeps two subscriptions
and skips web research. Project access includes a short sample of
relative paths. Use `--brief-only` to exclude both.
Local only, no network or no account checks → skip clients and web.
Before changing trees, preview without an action in the original root. Carry
forward the narrowest `scope` across roots, both rounds and balance checks.
No providers means stay local.
Inherit the current model and effort. Override only what the user names.
Pass `--model ID --effort LEVEL` when known (AGY ID with suffix).
Under /flow-team use its saved runner, scope and settings. Leave balances to flow.
Never guess. Only explicit approval of potential credits enables `--allow-fable`.

Standalone only, read `remaining_pct` after location selection
(`python3 -B "$runner" --usage start`) and afresh at wrap-up
(`--usage end`), even on partial failure. Apply scope flags throughout.
Show one compact line each (opening, latest), scoped Claude, Codex
and AGY percentages by window, unknown if unavailable. If excluded,
preview without an action and omit both readings.

For each round add the same scope and model flags, replace `en` with
the resolved conversation language and use a sanitized brief on quoted stdin.
Replace the example text and choose a delimiter absent from it.

```sh
python3 -B "$runner" --run --language en <<'TEAM_INPUT'
Brief for this round
TEAM_INPUT
```

Wait through parallel sessions and fresh evaluation. Use a long outer
timeout or background execution. Never duplicate a pending call.

## Step 1: Before PRE

Use `--run` with the goal, commitments, open questions and constraints.
Separate settled decisions from suggestions. Ask for an implementable
plan, risks and checks. Leave out your preferred answer. Check the
anonymous evaluation against user intent. Record the chosen design and
checks in PRE. No project edits before PRE.

## Step 5: Final review

Replace /go reviewer scheduling (including early Code review) with one
`--review` in place of `--run` after docs. Keep reviewed files stable.
Supply intent, PRE path, relevant context paths, scoped diff or base and
paths (including staged, unstaged and untracked files), deviations and
test results. Exclude unrelated work. For brief-only peers share only
authorized material, no unsolicited paths or diff. Reviewers may
challenge PRE. Check the `evaluation` against evidence. Cover missing
Code and Surface checks locally within scope, even on a successful call.
Apply /go Findings, fixes and tests under host control. Never assign
edits to subscription reviewers.

In both rounds use all eligible peers, even one. Each gets the same
brief. The runner shuffles reports for a fresh evaluator. Peers and
evaluators stay read-only and may delegate within scope. If the runner
or evaluation is unavailable, use permitted fresh native sessions or
handle that round locally. Never treat a failed review as clean.
Report material participation or evidence gaps briefly. No raw drafts
or vote counts. The host decides.
