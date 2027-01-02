---
name: flow-team
description: >-
  Work through todos unattended with go-team planning and review, plus independent advice on substantive leftovers. Triggers: /flow-team or explicit multi-model unattended execution. Includes status, stop and resume.
---

> **Language**: per `ai_context/skills_config.md §Language`. Use `conversation_language` for user-facing text and `content_language` for disk-bound output. Identifiers and prefixes stay English.

# /flow-team

Read [the sibling /flow](../flow/SKILL.md) in full and follow it once
with these changes. Use its runner, prompts, logs, locks and report.
Resolve sibling paths under `${CLAUDE_PLUGIN_ROOT}/skills` or relative
to this file in the mirror. Use Python 3.10+. Only an explicit request
for team execution enables team mode. For status, stop, stop now or
resume go straight to /flow Step 5. The saved mode and settings stand.

## Progress

Use /flow's steps and one short update per phase. Never run a second queue.

## Steps 1–3

Inherit the current model and effort. Apply the user's overrides by
field. Claude Code or Codex hosts each session. Use the same tier mapping
as [plan-team](../plan-team/SKILL.md) for peers. Preview locally from
the original root with `python3 -B "${CLAUDE_PLUGIN_ROOT:-.agents}/skills/plan-team/scripts/holo_team.py" --model ID --effort LEVEL`.
Use actual values. Include relevant flags below. Never start a discussion
or probe accounts during setup.

Default to available signed-in Claude Code, Codex and Gemini via AGY
subscriptions. No API keys or fallback. Apply user limits and project
exclusions before any call. Mirror `--only`, `--brief-only`, `--no-web`
and `--allow-fable` in the plan. Brief-only excludes peer project access
and the automatic sample of relative paths. If only peers are excluded,
use an empty peer list and disable peer web access and balances. Excluding only balances
keeps peers. If the entire run must be local, offline or without account
access, explain that fresh hosts need network access and a subscription
login and do not start. Respect red lines in both sessions.

Include the host pair, proposed peers, read-only access to the actual
project (including untracked files), public research and limits as
applicable in the single run confirmation. Flag Fable credit risk when
selected. Set `allow_fable` only with explicit approval of potential
credits for the host and peers. Otherwise agree on another host when
Fable would execute the run. Resolve routine
technical choices. Ask only about material decisions and missing inputs.

## Steps 4–5

Extend the same plan object with these fields, narrowed as agreed.

```json
{"mode":"team","team":{"providers":["claude","codex","gemini"],"project":true,"web":true,"balances":true,"allow_fable":false}}
```

Start once from the original root with the selected work directory in
`repo`. Only the runner checks balances, including on resume. Show one
compact opening line and one latest line at completion, scoped Claude,
Codex and AGY percentages by window. Mark unavailable readings unknown.
Omit excluded readings. On interruption label the last snapshot as such.
The existing opt-in completion email includes the latest line. Nested
/go-team calls never probe again. Note material skips.

- Each todo runs [go-team](../go-team/SKILL.md) once. Its host owns
  implementation, fixes and the approved full test command with /flow's
  parallelism and retry rules. Peers only plan and review.
- Fresh close-out requests one batch of anonymous opinions only for
  substantive leftovers. It decides and acts. No extra evaluator or
  general review. Keep /flow's conditional rerun after code fixes.
- No mid-run questions or new TODO entries. Lead the report with real
  decisions, blockers and actions, grouped by cause with affected IDs
  and a recommendation. Keep distinct decisions visible. Summarize
  outcomes briefly. Leave evidence in the report. Omit raw opinions.
