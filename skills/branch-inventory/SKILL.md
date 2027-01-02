---
name: branch-inventory
description: Read-only inventory of every local + remote branch, grouped by lifecycle bucket (age / ahead-behind / worktree). Triggers: branch inventory / what other branches exist / look at branch status / branch-inventory / clean up branches.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (logs / docs / commit messages / code comments / files written) uses `content_language`; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / progress-tool entry `content` / status lines / strategy declarations / findings rendered in chat) uses `conversation_language`. Code identifiers, file paths, field names, frontmatter keys, and structural prefixes (`Step N:`, `LOG:`, etc.) stay English regardless.

# /branch-inventory — Full-branch inventory

List every local + remote branch grouped by role, each annotated with git state + process binding.

**Read-only**: no `git checkout` / `merge` / `push` / `fetch` / `pull` / `branch -d` / `worktree prune` / `remote update` / `commit`, and no process is touched. The closing suggestions are listed, never executed.

## Step 0: Load skills config

Read `ai_context/skills_config.md` and pull:

- `## Main branch policy` → main branch name (typical: `main`)
- `## Protected branch prefixes` → protected prefixes (shape: `<prefix>/`)
- `## Background processes` → pgrep patterns + process artifacts (Step 5 uses them to link protected-prefix branches to active processes)

This skill degrades instead of stopping — an inventory is still useful without config. Any of these sections missing or entirely `(none)` → fall back to git defaults (main = `main`, protected = ∅, pgrep = ∅) and print a **config degraded** notice at the top of the output.

## Step 1: Parse $ARGUMENTS

- Empty / `all` → list everything
- Any other string → branch-name substring filter (show only branches whose name contains it)

## Step 2: Collect local branches

- `git branch -vv` → per row: branch name, HEAD short sha, tracking branch, ahead/behind counts
- `git for-each-ref refs/heads --format='%(refname:short) %(committerdate:iso-strict) %(contents:subject)'` → last commit ISO time + subject of every branch in one call (also for a branch named like a directory)
- Age = `now - last_commit`, printed as "3d 4h"; `now` comes from the `## Timezone` command template (system clock when that section is unavailable)

## Step 3: Collect remote branches

- `git branch -r` → every remote branch (drop `HEAD ->` rows)
- A remote branch with no matching local branch is tagged **remote-only**

## Step 4: Collect worktree bindings

- `git worktree list --porcelain` → each worktree's path / branch
- Build the branch → worktree reverse mapping

## Step 5: Link active processes (protected-prefix branches only)

For each branch matching `## Protected branch prefixes` (shape: `<prefix>/*`):

- Does the branch have an active worktree (Step 4 mapping)? If so, run `pgrep -f '{pgrep_pattern}'` against that worktree path, with the first letter in brackets (`'[t]rain.py'`), or it finds its own shell.
- Or — with or without a worktree — derive from the pid-file paths under `## Background processes` (shape: `<artifact-dir>/{unit_id}/…/*.pid`): the branch name contains the unit id ∧ the pid-file's process is alive.

Result: one "active process binding" flag per protected-prefix branch — true / false / unknown.

## Step 6: Group + output

One table per group, in this order. **An empty group is listed as "(none)"** so the full picture is visible at a glance.

1. **Main**: the single row for `{main_branch}`
2. **Resting branches**: long-lived branches other than main that park a stable line instead of in-flight work (e.g. `master`, a `<release-branch>`), when this repo has any
3. **Protected (active)**: protected-prefix branches with an active process binding
4. **Protected (abandoned)**: protected-prefix branches with no active process (likely abandoned)
5. **Other local**: all remaining local branches
6. **Remote-only**: branches that exist only on a remote

Row columns:

| branch | last commit (ISO + age) | ahead/behind | tracking | worktree | process | note |

When the branch count is > 50, show the first 20 rows per group + a "(… N more folded)" line, so the chat is not flooded.

End with a **suggested actions** summary:

- `Protected (abandoned)` → suggest checking whether `git branch -d` is safe (the user decides; the branch may still hold unmerged intermediate artifacts)
- Local branch ahead with unpushed commits → `/push` may be needed
- Local branch behind its tracking branch → the current one: `git pull`; any other: `git fetch <remote> <remote-branch>:<branch>` (`git pull` would only update the current one)
- Worktree whose directory is gone → `git worktree prune` may be needed
