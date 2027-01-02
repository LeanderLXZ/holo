Another session has just worked on {{ID}} with `/{{SKILL}}` and reviewed its own change. Settle what it left over, then settle the entry. This message is the instruction. Nobody is at the keyboard: never stop to ask, and do not call a skill.

Read first: the change log `{{LOG}}`, that session's closing messages `{{FINAL}}`, and the entry [{{ID}}] in `{{TODO}}`.

{{TEAM}}

## 1. The leftovers
They are everything under `## Leftover issues` of the log, and any problem or suggestion in the closing messages that is missing there. For each one read the code it is about, then decide:
- **dropped**: not real, or not worth doing.
- **fixed**: real, necessary and small enough for now. Fix it, with a test where one is possible.
- **merged**: real and necessary, but it belongs to an upcoming todo ({{UPCOMING}}). Write it into that entry: what to change, how to check it. The rest of the entry, its place and its state stay as they are.
- **user**: it needs the user's decision or action, or it is too large for now and fits no upcoming todo. A question for the user is always this one, also when you noted it in an entry.

No second review of the change, no search for new problems, no new todo entries.

{{TESTS}}

## 2. The entry
- What the entry asks for is done → move it to `{{ARCHIVE}}`, the way the guide in `{{TODO}}` says. Otherwise it stays, cut down to what is left and why.
- After any change to an entry refresh the index as the guide says.
- Can a todo that needs {{ID}} start? Yes when what it builds on is there and works, even if {{ID}} itself stays open for an outside step.

## 3. Write it down, commit, end
Append `## Close-out` to `{{LOG}}`: one line per leftover with what it is, the decision and the reason; "none" when there was nothing. Then put everything into one commit; a change in the tree that is not yours goes into one of its own before it, named in `## Close-out`. It is the last step: change and test nothing after it. Return the structured result: `items` holds every leftover and nothing else, each understandable by itself, in the language of the log.

## Limits
{{LIMITS}}
