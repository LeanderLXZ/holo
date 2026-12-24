/holo:go {{ID}}

Nobody is at the keyboard. The user confirmed a run over several todos once and reads the result at the end. This message is the instruction for {{ID}}; its entry in `{{TODO}}` is the plan.

## Already answered
- Work location: in place on `{{BRANCH}}`, commits included. No other branch, no worktree.
- Extra check: {{CHECK}}.
- What the user decided for this todo: {{ANSWERS}}
- Everything else that is undecided: never stop to ask. Take the simplest choice that is easy to undo and write it down under `## For the user`.

## Different from a run with a person
- Do {{ID}} only. The todos it builds on are in place; an outside step they still wait for is no reason to stop.
- When you write the PRE log, open two more sections at its end and fill them as you go. Headings exactly like this, "none" when there is nothing:
  - `## Leftover issues`: everything found and not fixed, review findings included, and what you would have suggested for the todo list. For each: where, when it happens, what it causes, why it was left.
  - `## For the user`: every choice the entry left open and you made in the user's place (what, why, how to undo it), and everything only a person can do (exact steps). Not what was settled already, and no ordinary implementation details.
- Leave `{{TODO}}` and `{{ARCHIVE}}` as they are. Another session settles the entry afterwards.
- A step that needs something outside (an account, a device, a delivery, a person) is written down as "not accepted, waits for ..."; do all the rest. Never report a stand-in as the real thing.
- End your turn only when the log has `DONE` or `BLOCKED` under `## Completed` and everything is committed. Wait for background tasks you started.

## Limits
- Commit to the local branch `{{BRANCH}}` only. No push, force, amend, rebase, reset or stash; never bypass a hook.
- Work only in this repository and, for temporary files, in `{{TMP}}`; delete large ones once they are used. No `sudo`, no system settings, no other project, no search for credentials.
- Stop only processes you started yourself.
{{RED_LINES}}
