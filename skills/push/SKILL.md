---
name: push
description: Fast-forward push a local branch to its remote (default = current, never main). No force / no protected branches. Triggers: push / push it / push up / /push <branch>.
---

> **Language**: per `ai_context/skills_config.md §Language` — user-facing surface (chat prose, the tracking question, progress entries, the ahead / behind and result lines) uses `conversation_language`; disk-bound output uses `content_language` (this skill normally writes none). Branch and remote names, commit SHAs, the `Step N:` prefix and quoted git stdout/stderr stay English.

# /push — Push a branch to remote

Push one local branch to its remote as a fast-forward, and nothing else: no commit, no merge, no rebase, no checkout — the working tree is not touched.

Only one state is pushed: local ahead of a remote that is its ancestor. Anything else (remote has commits the local branch lacks, no tracking, a failed push) → stop and hand the decision to the user; do not work around it. No `--force` / `--force-with-lease` / `--no-verify` / `--no-gpg-sign` unless the user explicitly authorizes it in this turn.

## Progress

Track the steps so the run cannot lose its place (`$ARGUMENTS` parsing is not a step):

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 1 ~ Step 3 before starting (`Step N: <title>`, all `pending`); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`.

## `$ARGUMENTS` parsing

- Empty → target branch = `git rev-parse --abbrev-ref HEAD` (the current branch). Detached HEAD (output `HEAD`) → stop and report; ask the user to check out a branch first.
- Otherwise → target branch = `$ARGUMENTS` trimmed of surrounding whitespace. It is a single token; extra tokens → stop and ask the user to restate.

## Step 1: Verify target branch

- `git show-ref --verify --quiet refs/heads/<target>` confirms the local branch exists (a tag does not count); missing → stop and report.
- `git config --get branch.<target>.remote` + `branch.<target>.merge` give the tracking remote and remote branch name.
  - No tracking → look at `git remote -v`. No remote → say so and stop. One → stop and ask whether `git push -u <remote> <target>` should set it up. Several → name them with their addresses and let the user pick, without a recommendation: one of them may be public. Continue only on an affirmative reply (then `<remote>` / `<target>` are the remote / remote branch, and the Step 3 push carries `-u`).
  - The remote branch has another name than `<target>` (a branch cut from `origin/main` tracks `main`) → stop and ask: a branch `<target>` of its own, tracked from now on (`-u`; recommended; which remote: as without tracking), or really `<remote>/<remote-branch>`?
  - The remote branch to push to does not exist yet → nothing to compare: skip the Step 2 fetch and ahead / behind check and list the commits this remote does not have (`git log --oneline <target> --not --remotes=<remote>`).
- HEAD does not need to be on the target branch: `git push <remote> <target>:<remote-branch>` pushes it without a checkout.

## Step 2: Pre-push inventory

- `git fetch <remote> <remote-branch>` for the latest remote ref.
- Ahead / behind: `git rev-list --left-right --count <target>...<remote>/<remote-branch>`
  - ahead=0, behind=0 → already in sync: print "nothing to push", skip Step 3, wrap up.
  - ahead>0, behind=0 → fast-forward is possible; go to Step 3.
  - behind>0 (whatever ahead is) → the remote has commits the local branch lacks: **stop and report**; the user decides (pull / rebase / abandon). Never resolve this with a force push.
- List the ahead commits (`git log --oneline <remote>/<remote-branch>..<target>`) so the user can see what is about to go out.

## Step 3: Push

- `git push <remote> <target>:<remote-branch>` with no flags beyond the `-u` agreed in Step 1.
- Success → re-run `git rev-list --left-right --count <target>...<remote>/<remote-branch>` to confirm 0/0 and print the result.
- Failure (hook block, permissions, network, …) → print the raw error and stop; the user handles it. No retry, no bypass.
