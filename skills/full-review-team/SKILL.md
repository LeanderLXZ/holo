---
name: full-review-team
description: >-
  Audit an entire repository with independent subscription models and a fresh evaluator. Use for /full-review-team or an explicit multi-model repository audit. A single change or an ordinary /full-review uses its own workflow.
---

> **Language**: per `ai_context/skills_config.md §Language`. Use `conversation_language` for user-facing text and `content_language` for disk-bound output. Identifiers, report headings, IDs and prefixes stay English.

# /full-review-team

## Progress

Read [the sibling /full-review](../full-review/SKILL.md) in full. Follow
its five steps once with these overrides. One host owns the report and
its local commit. Only the report may change. No tests, fixes, TODO
registration, push or follow-on skills. After compaction re-read both
entries and continue from the current phase.

## Step 0: Scope and opening balances

Use /full-review's configuration, plus `## Sensitive content placeholder
rules`. Run Python 3.10+ at the project root. Resolve `runner` to the
absolute sibling [holo_team.py](../plan-team/scripts/holo_team.py) under
the plugin or mirror. Claude Code, Codex and AGY can host. Inherit model
and effort unless the user overrides either field. Pass the resolved
`--model ID --effort LEVEL` when known, including AGY's effort suffix.
Keep the same settings and shared tier mapping throughout. Never guess.
Potential Fable credits require explicit approval (`--allow-fable`).

Use eligible signed-in Claude Code, Codex and Gemini via AGY subscriptions,
including a single available client. No keys or API fallback. By default
each may investigate the real working tree including untracked files and
research public sources. Read-only is an instruction. Respect client
permissions and keep private details out of public queries.

Apply user limits before any probe and to every session and delegate.
Use `--only claude codex` for that subset (Gemini ID `gemini`),
`--brief-only` to exclude project access and the automatic sample
of relative paths, and `--no-web` to skip public research.
Local only, no network or no account access excludes
all subscriptions and probes. Respect host restrictions separately.
A full audit needs access to the repository. Explain any gap.

Pass the same flags on every command. Run
`python3 -B "$runner" --usage start`. Show one compact opening line with selected
providers' `remaining_pct` by window, labelled Claude, Codex and AGY as
applicable. Mark unavailable values unknown. When balances alone are
excluded, preview without an action and omit both readings. Honor any
narrower returned `scope`. No eligible route means a local audit.

## Step 1: Prepare one neutral brief

Follow the project reading order. Include the focus from `$ARGUMENTS`,
resolved Code and Surface scope, project commitments, constraints,
core keywords and any exceptions. Leave out your expected findings.
For brief-only peers include only authorized material. Never copy secrets.
Use a quoted delimiter absent from the brief.

## Step 2: Independent audit and adjudication

Replace ordinary reviewer scheduling with one call. Apply Step 0 flags
and substitute the actual conversation language and brief.

```sh
python3 -B "$runner" --audit --language en <<'AUDIT_INPUT'
Shared audit brief
AUDIT_INPUT
```

Wait for completion with a long outer timeout or background execution.
Never duplicate a pending call. Each model receives the whole checklist
and may split work internally. Independent overlap across models is
intentional. Avoid duplicate work within a branch. The fresh evaluator
checks shuffled anonymous findings in one pass.

Check the final JSON object's `evaluation` against the evidence. Read
cited lines for High, Medium and pivotal disputes. You can overturn the
memo. Cover actual gaps locally where allowed. If no usable evaluation
arrives, apply ordinary /full-review to the uncovered scope, including
the full audit if needed. Disclose material gaps or lost independence.
Never count a failed call as clean or infer consensus.

## Steps 3–4: One report and summary

Follow the shared report protocol. Use the host model for the header
and filename, a `team-` theme prefix, and `/full-review-team` in the
commit subject. Record coverage and material limitations without raw
opinions, author attribution or account data. Do not save branch reports.

After the audit, including partial failure or fallback, refresh once
with `python3 -B "$runner" --usage end` if opening checks were in scope.
Show the latest line in the summary before the final `Report:` line.
Keep balances out of the archive. Never infer cost from changes.
