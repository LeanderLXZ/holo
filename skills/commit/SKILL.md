---
name: commit
description: Commit the current working tree — choose all-as-one (fast) or scan & split into logical units; safety-net checks (forbidden paths / large files) run silently. No push / force / amend. Triggers: commit / commit it / commit the current changes.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (the commit message, any in-place file edit such as a `.gitignore` addition) uses `content_language`; user-facing surface (chat prose, `<ask tool>` prompts and option labels, progress entries, the wrap-up `commit OK: <sha> <subject>` line) uses `conversation_language`. Code identifiers, file paths, field names, frontmatter keys, structural prefixes (`Step N:`, `commit OK:`), commit SHAs, branch names and quoted git stdout/stderr stay English. Re-stated at the output point: **Step 3**.

# /commit — Quickly confirm and commit the current changes

Run a light check of the current working tree, then commit. No full-repo review and no `ai_context` / `docs` alignment — that is `/go`'s job. Judging whether each change deserves its own commit and splitting into logical units is the expensive part, so it is opt-in (the Step 1 mode choice); the cheap safety net (Step 2) always runs and stays silent unless it finds something.

`/commit` only commits: no `git push`, no `--force`, no `--amend`, no branch switch, no merge, unless the user explicitly asks. Cross-branch sync is `/forward`.

`$ARGUMENTS`, when present, is taken as a whole as the hint / subject for the commit message; when empty the message is summarised from the diff.

## Progress

Track the steps so the run cannot lose its place:

- **Runtime has a structured progress tool** (Claude Code `TodoWrite` / Task tools, Codex `update_plan`) → register Step 0 ~ Step 3 before starting (`Step N: <title>`, all `pending`); on entering a step mark it `in_progress` and the previous one `completed`; close the last one at the end. Entries are user-facing → `conversation_language` (`Step N:` stays English). Do not also print progress lines in chat.
- **No such tool** → print one line `Step N: <title>` in `conversation_language` on entering each step. No checkbox block.
- A skipped step is never silent: print `Step N skipped (reason: …)`.

**<ask tool>**: Claude → `AskUserQuestion` (max 4 questions per call); other runtimes → list the question + options in the response and let the user answer in one pass.

## Step 0: Load skills config

Read `ai_context/skills_config.md` and apply the contract in its header: file or a required `##` header missing → stop and report what is missing; body `(none)` or empty → skip the related step; a listed path that does not exist → stop and report the drift.

This skill uses: `## Do-not-commit paths` (Step 2 safety net; entries are match patterns; one absent on disk matches nothing — not drift).

## Step 1: Change scope + commit mode

- `git status` + `git diff --stat` to inspect the working tree and the index.
- Another skill handed over a list of files → that list is the change set of all steps below; whatever else is changed stays as it is.
- **Nothing to commit** (clean working tree, empty index) → print "no changes to commit" and end; the remaining steps are skipped.
- Otherwise **<ask tool>**, one question — `How to commit <N> changed files?`:
  1. **All changes as one commit (fast) (recommended)** — no per-change worth-judging, no logical split; the whole change set is staged and committed in one go (Step 3 mode A). Best for a single-topic working tree.
  2. **Scan & split into logical commits** — read the diff, flag noise (whitespace-only / temp debug / accidental save) and group the rest into independent commits (Step 3 mode B). Best for a mixed working tree.

Keep the pick as `<MODE>` (A = all-as-one / B = scan-split). Step 2 runs in both modes.

## Step 2: Safety net (silent unless triggered)

Cheap checks over the change set. All clean → go on without narration (at most one line `pre-commit checks: clean`). Something found → stop and ask the user; do not decide for them and do not bypass.

- **Forbidden paths** — the change set against `## Do-not-commit paths` (skip when `(none)`), with `.gitignore` + `ai_context/conventions.md` as fallback. `.gitignore` already keeps *untracked* ignored files out; this layer catches *tracked* files and policy paths `.gitignore` cannot express.
- **Untracked files** — `git ls-files --others --exclude-standard`; for any that look relevant, ask: include / add to `.gitignore` / leave alone.
- **Large or binary files** (> 1MB, or binary) — list them separately and ask the user to confirm inclusion; a blob is hard to take back out of history.
- **Anything else suspicious** — unresolved conflicts, an unexpectedly huge diff — is asked about the same way.

## Step 3: Commit

> **Language**: the commit message is disk-bound → `content_language`. It paraphrases the change, so translate the gist; do not carry the conversation's language over. Repo-convention prefixes (`feat:` / `fix:` / `log:` / `docs:` …, per `git log --oneline -10`) stay English. Any preview text around the commit and the `commit OK: <short-sha> <subject>` line are user-facing → `conversation_language`.

- Message style follows `git log --oneline -10` (prefix / verb tense / language convention). `$ARGUMENTS` non-empty → expand it as the subject; otherwise summarise from the diff.
- Stage by name and look before you commit, in a call of its own: `git add <files> && git diff --cached --name-only`. Only files of this commit → `git commit -m '<message>'` (no `'` in the message; a longer one with `-F <file>`). Never `git add -A` / `git add .` — that is how a sensitive or stray file gets staged unseen.
- Also a file that does not belong to this commit, staged by another session → `git commit … -- <files>`, deleted files and old names included: the other one stays out, and staged.
- No branch checked out (`git branch --show-current` is empty) → say before committing that the commit will belong to no branch, and ask.
- **Mode A (all-as-one)** — stage the whole change set, one commit, no split.
- **Mode B (scan-split)** — group the change set along logical units; independent topics get separate commits, unrelated topics are not stuffed into one.
- After the commit(s), `git status` confirms a clean tree. Print one line `commit OK: <short-sha> <subject>` (one per commit in mode B).
