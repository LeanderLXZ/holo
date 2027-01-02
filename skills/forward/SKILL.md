---
name: forward
description: Merge the current branch into one or more sibling branches with per-branch conflict triage. No push / force / rebase. Triggers: forward / sync to develop / push commits to other branches / push to X Y Z.
---

> **Language**: per `ai_context/skills_config.md §Language` — user-facing surface (chat prose, `<ask tool>` prompts and option labels, progress entries, the notes and status text of the classification and result tables) uses `conversation_language`; disk-bound output uses `content_language` (this skill writes none of its own — merge commits keep git's default message). Branch names, git terms (`ff`, `merge commit`, `HEAD`), the `Step N:` prefix and quoted git stdout/stderr stay English.

# /forward — Explicit branch sync

`git merge` the latest commit of the current branch (the source) into one or more target branches — fast-forward or merge commit, nothing else:

- **Pure merge.** No `git push`, no `--force` / `--force-with-lease`, no `--amend`, no `git rebase`, no `git reset`. The only ref operation besides `git merge` is `git merge --abort` on a conflict. Pushing is `/push`, separately.
- **Conflicts are never resolved here.** A merge that conflicts is aborted and the branch is marked for the user — also when the user chose "merge anyway". No half-merged state is left behind.

## Progress

Track the steps so the run cannot lose its place (`$ARGUMENTS` parsing is not a step):

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 0 ~ Step 5 before starting (`Step N: <title>`, all `pending`); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`.

**<ask tool>**: Claude → `AskUserQuestion` (max 4 questions per call, batch beyond); other runtimes → number the questions with their options in the response and let the user answer in one pass (same batches of 4).

## `$ARGUMENTS` parsing

`$ARGUMENTS` = space-separated list of target branch names.

1. **Empty** → targets = every local branch from `git branch --format='%(refname:short)'` except the current one. The main branch among them is merged only after a question (Step 2, 🔒).
2. **Non-empty** → each token is a target branch name. All tokens become candidates; existence and sync state are Step 2's business.

The source is always `git branch --show-current`. `/forward` takes no source argument: to forward from another branch the user runs `git checkout <source>` first.

## Step 0: Load skills config

Read `ai_context/skills_config.md` and apply the contract in its header: file or a required `##` header missing → stop and report what is missing; body `(none)` or empty → skip the related step; a listed path that does not exist → stop and report the drift.

This skill uses: `## Protected branch prefixes` and `## Main branch policy` (Step 2 🔒 class), `## Background processes` (Step 2 ⚙️ class; artifact / log entries are run-time outputs; one absent on disk means no output yet — not drift).

## Step 1: Pre-check

- `git branch --show-current` → source branch. Detached HEAD → stop and report; ask the user to check out a branch first.
- `git status --porcelain`:
  - **dirty** (any staged / unstaged / untracked-not-ignored change) → **stop and report**: `/forward` does not run from a dirty source and does not stash on the user's behalf. The user runs `/commit` or `git stash -u` first.
  - clean → Step 2.
- Source has no commits (empty repo / brand-new branch) → stop and report.

## Step 2: Candidate triage (classification)

Classify each target branch. ❌ and ✅ come first: there is nothing to merge, so nothing to ask.

| Label | Trigger | Follow-up |
|---|---|---|
| ❌ missing | `git show-ref --verify --quiet refs/heads/<branch>` fails: no local branch of that name (a remote branch or a tag is none) | Skips Step 3 and Step 4; noted in the final result |
| 🔒 protected | Branch matches a prefix in `## Protected branch prefixes` (`(none)` → no prefix), or it is the main branch and either nobody named it (`$ARGUMENTS` empty) or the `Rule:` of `## Main branch policy` speaks against the merge. The main branch is the one named there; no local branch of that name → `main` / `master` | Step 4 prompt (default suggestion: skip) |
| ⚙️ has process | A pgrep pattern from `## Background processes` matches, first letter in brackets (`pgrep -f '[t]rain.py'`), or it finds its own shell (`(none)` → class never triggers) | Step 4 prompt (default suggestion: skip) |
| 💾 dirty | The branch's worktree has uncommitted changes (`git -C <worktree> status --porcelain` non-empty; a branch with no worktree was never checked out → treated as clean) | Step 4 prompt |
| ✅ already synced | `git merge-base --is-ancestor <source> <branch>` returns 0 (source is an ancestor of branch) | Skips Step 3 and Step 4; final result says "already synced, skipped" |
| ⚠️ pre-check conflict | Dry-run finds a merge conflict — git ≥ 2.38: `git merge-tree --write-tree --no-messages <source> <branch>`, non-zero exit = conflict; older git: `git merge-tree $(git merge-base <source> <branch>) <source> <branch>` and scan the output for `<<<<<<<` markers | Step 4 prompt |
| 🟢 mergeable | None of the above | Step 3 batch merge |

Print a small classification table, one line per branch (`<branch> | <label> | <one-sentence note>`), so the user has the whole picture before anything is merged.

## Step 3: Batch unobstructed merge

Merge every 🟢 branch one by one, **without asking** (a target equal to the source is skipped).

**How one branch is merged**, here and in Step 4: always in a worktree, never by a checkout in this directory. Other sessions may be working in it, and a checkout silently replaces a local file that git ignores, such as `.env`, when the branch still tracks one of that name.

- **Open in a worktree** (`git worktree list`) → that one. First look whether a file the merge adds (`git -c core.quotePath=off diff --no-renames --name-only --diff-filter=A <branch>...<source>`) already lies there, ignored: the merge would replace it → do not merge this branch, name the file in the final result.
- **Otherwise** → a temporary one: `git worktree add <temp dir> <branch>`, and `git worktree remove <temp dir>` when its merge is done or aborted.
- The merge: `git -C <worktree-path> merge <source>`; to take it back: `git -C <worktree-path> merge --abort`.
- Git refuses for another reason (a worktree whose directory is gone, a hook) → leave the branch as it is, give git's message in the final result, go on with the next.

- For each branch:
  - fast-forward → print `✅ <branch>: ff-merge OK`
  - merge commit → keep git's default message (`Merge branch '<source>'`); print `✅ <branch>: merge commit OK`
  - **unexpected conflict** (the Step 2 dry-run said clean; state changed underneath) → abort, mark the branch ⚠️ for the Step 4 prompt, and keep going with the next branch.

## Step 4: Prompt per obstructed branch

- **❌ missing / ✅ already synced** → no prompt; they go straight to the final result.
- **🔒 protected / ⚙️ has process / 💾 dirty / ⚠️ pre-check conflict / Step 3 unexpected conflict** → ask per branch via **<ask tool>**, with these options:
  1. **Skip this branch (recommended)** — leave it untouched; the final result records "skipped: <reason>".
  2. **Merge anyway** — left out for both ⚠️ classes, which would only conflict again, and for a worktree with a merge of its own under way (`git -C <worktree-path> status` says so), which an abort would destroy:
     - **🔒 / ⚙️** → merge as in Step 3.
     - **💾 dirty** → the same, in the branch's worktree. The target's uncommitted changes stay intact. If git refuses the merge because it would touch them, return to the prompt and ask the user to commit / stash in the target worktree first.
     - On conflict abort and mark "⚠️ conflict, manual fix needed".
  3. **Stop, I'll handle it manually** — end `/forward` here: print what is done and what is still pending, then stop the whole skill.

Once every obstructed branch has been asked about, go to Step 5 whatever the answers were.

## Step 5: Final result list

Always print the result — `Source branch: <source>`, then a table with one row per target branch and its status (wording in `conversation_language`), one of:

- `✅ merged (ff)`
- `✅ merged (merge commit)`
- `✅ already synced, skipped`
- `⏭ user chose to skip (reason: <label>)`
- `⚠️ conflict, manual fix needed`
- `⏭ not merged: <file> is a local file there, ignored by git`, or `⏭ not merged: <git's message>`
- `❌ branch missing`

End with `Current HEAD: <source>`, confirming `/forward` did not leave the user on another branch.
