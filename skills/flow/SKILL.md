---
name: flow
description: >-
  Run a list of todos unattended — all questions once at the start, a fresh /go session per todo, one report at the end; also status / stop / resume. Triggers: flow / run these todos one after another / work through the todo list on your own.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (the sentences in `plan.json`) uses `content_language`; user-facing surface (questions and option labels, the list, the evidence, status, the report) uses `conversation_language`. Code identifiers, file paths, field names, todo IDs, quoted output and structural prefixes (`Step N:`) stay English regardless.

# /flow — run a list of todos unattended

The user answers everything once. After that a runner works through the todos alone: a fresh session runs `/go` on a todo, another fresh one settles what it left over, then the next todo starts. One report at the end holds everything a person still has to look at.

`$ARGUMENTS`: todo IDs, or words for which ones. `status`, `stop`, `stop now` and `resume` go straight to **Step 5**; behind the last three the name of a run can follow.

- **One confirmation covers the whole run**, its local commits included (Step 3). Nothing is asked after it. The runner never pushes.
- **One run per directory.** The main directory of a repository and each of its worktrees can have a run at the same time, but never with the same todo.
- **Claude Code and Codex**: the sessions run with the tool `/flow` is called from, or with the other one when the user wants that. On any other runtime say so and stop. Codex reads the skills from `.agents/skills/`; without that mirror the start is refused, and `/holo:update` in Claude Code creates it.

**<flow>** = `python3 -B "${CLAUDE_PLUGIN_ROOT}/skills/flow/scripts/holo_flow.py"`, written out in every call (zsh takes a command kept in a variable for one word); when the variable is unset, `scripts/holo_flow.py` next to this file. It prints English: pass it on in `conversation_language`. It writes outside the repository and talks to systemd: in a sandboxed Codex session run it, and `systemctl` too, with approval outside the sandbox. In Codex skills are called with `$`: tell the user `$flow status`, `$flow stop`, `$flow resume`.

**<ask tool>** = `AskUserQuestion` (at most 4 questions per call). Not available → write the questions with their options and end the turn.

## Step 1: Look around, then ask once

Read `ai_context/skills_config.md` (file or a needed section missing → stop and report): `## Language`, and from `## Activity sources` the paths of the change logs, the todo list and its archive. Look, without asking: branch, `git status`, the todo list's index, `<flow> status` (the runs of this repository, in all its directories).

- **A run is working** → a second one can start beside it, nobody has to stop it or wait for it. Offer neither its directory nor its todos, nor a todo that needs one of them. Uncommitted changes in its directory are its own: leave them alone.
- **A run has stopped** → tell the user, `/flow resume` goes on with it; go on here only if they want a new one.
- **A run has archived todos on a branch that is not merged here** → `status` shows it until it is merged. The todos still look open here: leave them out too.

Use the current tool, model and effort. Override only the fields the user specifies. A named model selects its tool. For an explicit tool switch alone use the corresponding tier and effort from the [shared router](../plan-team/scripts/holo_team.py). Preserve the resolved settings in the plan for execution, close-out and resume. Use the actual session settings, including Claude's `ANTHROPIC_MODEL` and `CLAUDE_EFFORT` when present or Codex's latest `turn_context` for this thread. Ask only for missing information that cannot be inferred reliably. Ordinary /flow uses no subscription peers.

Use one **<ask tool>** call for unresolved choices only, recommendation first:

1. **Which todos** (only when `$ARGUMENTS` leaves it open): recommend a set by ID, the ready entries that a session can finish without a person; other sensible sets as options.
2. **Where**: in place on `<branch>`, or in a worktree on a new branch (`git worktree add -b flow-<date> ../<repo>-flow`; directory or branch taken by an earlier run → another name), which leaves this directory free for the user and for another run. A worktree holds only what is committed: commit new todo entries first, and name ignored files the tests need, such as `.env` or a virtual environment. Uncommitted changes in the tree → the options are to commit them first or to take the worktree; a run starts from a clean tree only.
3. **How**: in the background (goes on after this session is closed; needs `systemctl --user show-environment` to work), or in the foreground (ends with this session). From Codex recommend the background: its commands are killed at the end of a turn, so a foreground run works only while you stay in the turn and wait for it.

## Step 2: Work out the plan

Read the chosen entries in full and the code they touch, as far as these points need it:

- **needs**: B needs A when B cannot be done, or would be done wrong, without A. If A fails, B is skipped, so a mere preference is no need; it only decides the order. Check what an entry's **Deps** claims and look for what it leaves out. An unfinished todo outside the list that one of them needs → recommend adding it or leaving the dependent one out.
- **Open questions**: whatever an entry leaves to the user, and every choice you would otherwise make for them. Each becomes a question with your recommendation. A step only a person can do later (an account, a device) is no question; the report will name it.
- **Test command**: the project's full test run, from its docs or configuration; none → `""`. Look also at the `test_command` of the last run here: `plan.json` next to the report that `<flow> status` names. Only a serial form in the docs and a pass takes more than about 15 minutes (docs, change logs or the last run say so; otherwise tell the user that the time is not known) → propose a parallel form in the list, the last run's if it had one. Half the CPU cores to start with, fewer when something else runs on the machine; try it on a few tests first. Tests that cannot run side by side (one shared database or port) stay serial. Command and number of processes belong in the project's docs: a parallel form the user accepts goes there in Step 4.
- **Red lines**: what a session working alone must never do in this project (real money, production, customer data, external services ...), drafted from `ai_context/` and the docs without asking. Push, force, rewriting history, `sudo` and work outside the repository are ruled out already.

## Step 3: Show the list and confirm once

Show a table in running order: todo · what it does, in one plain sentence · needs · why at this place. Below it, one line each: where and how, tool, model and effort, test command (for a proposed parallel form also how long a pass takes now and which docs file gets it), red lines, and that the run stops at 90 % of the weekly usage. For Codex one more: its sessions run with full access, no sandbox and no approvals, so nothing but the limits in the prompt holds them back; a Claude session has risky actions denied. And one while another run works in this repository: both change the todo list and the docs, each on its own branch, so merging them can give conflicts, and tests that need the same port or database disturb each other.

Then the **<ask tool>**: the open questions, and last **Start the run?** (start / change something / cancel). More than one call can hold → the next call follows directly. This is the last time anything is asked.

## Step 4: Start and show that it works

Create the worktree or commit the changes if that was chosen. A parallel test command that was accepted: write it into the docs in the work directory and commit that. Write the plan to a temporary file outside the repository, the user's answers with the todo they belong to:

```json
{"repo": "<work directory>", "branch": "<branch>", "tool": "<claude or codex>", "model": "<model id>", "effort": "<effort>",
 "test_command": "<command or empty>", "red_lines": ["<sentence>"],
 "log_dir": "logs/change_logs", "todo_file": "docs/todo_list.md", "archive_file": "docs/todo_list_archived.md",
 "todos": [{"id": "T-A", "needs": [], "answers": "<what the user decided>"},
           {"id": "T-B", "needs": ["T-A"], "answers": ""}]}
```

`<flow> start <plan.json>`; for the foreground add `--foreground` and run it as a background task of this session: `<flow> status` then gives the evidence, and when the task ends, present the report (Step 5). `not started: …` → correct what is wrong in the plan and start again; anything else goes to the user, also a directory or a todo that another run has.

In the background the command waits for the first session and prints the evidence itself. Tell the user: the runner works (process, first todo, model), whether it survives closing this session, logout and a reboot, where the report is, and `/flow status`, `/flow stop`, `/flow resume`. Then end the turn, without watching the run.

## Step 5: status · stop · resume

`status` shows every run of this repository that matters now, the one of this directory first. `stop` and `resume` are for one run: put its name behind them (`<flow> stop <run>`) when the user says which one or this conversation started it. Otherwise call them without: they act when only one run can be meant, else they do nothing and list the runs → ask the user which, also when one of them is in this directory. More than one → a call for each. Runs they report as not touched: tell the user.

- `status` → `<flow> status`. Still running → a few lines: what is done, what is running, what waits for the user.
- **Run finished or stopped, or the user asks for the result** → read its `REPORT.md` in full and present it in this order:
  1. **What needs the user: every single item**, grouped by todo and in plain words: open questions, decisions taken in their place with how to undo them, steps only a person can do. Leave none out and do not merge different ones.
  2. The result per todo in one line; for one that is not archived, the reason.
  3. What became of the leftovers, and problems during the run.
  4. The path of the report. A run in a worktree: `/forward <branch>`, called there, brings its work to `<branch>`. Say so only when no run is working in the directory of `<branch>`, otherwise that it has to wait: the merge would change the files under that run. Always with the name, without one it merges into every local branch.
- `stop` → `<flow> stop`: ends after the current step, normally with a clean tree (while the run waits for a usage limit it ends at once). `stop now` → `<flow> stop --now`: at once; uncommitted work stays in the tree. Before `resume` that tree and the branch should be as the run left them.
- `resume` → `<flow> resume`, for a run in the foreground as a background task: goes on where the run stopped, in the same session. Show the evidence as in Step 4. `not resumed: …` → tell the user what stands in the way.
