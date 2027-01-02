---
name: notify-setup
description: Guided setup of holo's opt-in email notifications for this project on this machine — show state, enable / disable, set the recipient, send a test mail. Configures only; skills send by themselves. Triggers: notify-setup / set up email notification / turn notifications on or off / change the notification address.
---

> **Language**: per `ai_context/skills_config.md §Language` — disk-bound output (the only file written is `.holo.local.json`, whose keys and values are data and are never translated) uses `content_language`; user-facing surface (chat prose / `AskUserQuestion` prompts and option labels / progress-tool entry `content` / the state report / the closing line) uses `conversation_language`. Code identifiers, file paths, field names, environment-variable names, CLI flags, quoted script output, and structural prefixes (`Step N:` etc.) stay English regardless.

# /notify-setup — set up email notifications

Turns holo's email notifications on or off **for this project on this machine**, sets the recipient and proves the setup with a test mail. It is the only place the setting is changed: `/holo:init` offers it once, nothing else asks.

**This skill configures; it does not notify.** Skills that report job events (`/go`, `/flow`) call the bundled notifier script themselves at their own event points. They never invoke this skill, and a project without the config stays silently off.

What holds throughout:

- **One file is written, by the script**: `.holo.local.json` at the main repo root — git-ignored, machine-local, per project. Nothing else on disk changes; `.gitignore` is never edited here.
- **The SMTP password never enters the conversation.** SMTP settings live in environment variables the user sets themselves. Do not ask for the password, do not echo any variable's value — `status` reports names only.
- **No commit.** The file is ignored, so there is nothing to commit.

**<ask tool>**: Claude → `AskUserQuestion`; other runtimes → list the question + options in the response and let the user answer in one pass.

**<notify>**: the bundled script `${CLAUDE_PLUGIN_ROOT}/skills/notify-setup/scripts/holo_notify.py` (run with `python3`). When `${CLAUDE_PLUGIN_ROOT}` is unset, use `scripts/holo_notify.py` next to this file (the `.agents/skills/notify-setup/` mirror or the installed plugin root).

## Step 1: Show the current state

Run `python3 <notify> status` and report it in `conversation_language`: whether the config file exists, whether notifications are on, the recipient, and which of `HOLO_SMTP_HOST` / `HOLO_SMTP_USER` / `HOLO_SMTP_PASSWORD` are set.

## Step 2: Ask what to do

**<ask tool>**, one question, options by the Step 1 state:

- **Off or not configured** → **Enable** / **Leave off**.
- **On** → **Change the address** / **Send a test mail only** / **Disable** / **Keep as is**.

For **Enable** and **Change the address**, get the recipient address (the ask tool's free-text option; one address, or several separated by commas). **Leave off** / **Keep as is** → say nothing changed and end. **Send a test mail only** → Step 4.

## Step 3: Write the config

Run the matching command:

```
python3 <notify> configure --enable --to '<address>'   # Enable
python3 <notify> configure --to '<address>'            # Change the address
python3 <notify> configure --disable                   # Disable (keeps the address)
```

The script prints `configure: refused — …` and writes nothing when it will not proceed:

- **The address is not valid** → say so and ask for it again (Step 2's address ask), then re-run.
- **The config path is not git-ignored, is tracked by git, or cannot be verified** (the address would be committable) → **stop**: show the script's message, which says what to change, and end. Do not edit `.gitignore`, do not untrack the file yourself, and do not write the file by another route.
- **Any other refusal** (an existing file that is unreadable, a directory that is not writable) → show the message and end.

After **Disable**, confirm in one line and end.

## Step 4: SMTP check + test mail

Run `python3 <notify> status` again and branch on its last line, `ready:` — that line alone decides, whatever the per-variable lines say.

- **`ready: no (missing …)`** → the SMTP settings are not in this session's environment. Guide a **one-time, per-machine** setup: once done, every later session and every project on this machine picks it up (only the recipient is per project). First look, without reading any file's content:
  - `test -f ~/.holo-smtp.env` — is the settings file there?
  - `basename "$SHELL"` — picks the startup file: `zsh` → `~/.zshenv` (read by every zsh, including the non-interactive shells agents run commands in); `bash` → `~/.bashrc` (an agent started from a terminal inherits it); another shell → that shell's equivalent.

  **File present** → the settings exist but this session did not load them. Check the startup file for the load line (`grep -qF .holo-smtp.env <startup file>`); missing → give the user step 3 below; present → the session predates it, so go to "restart" below.

  **File absent** → give the user the three steps below, with the startup file filled in, to run in their own terminal. The password goes into the file through an editor — never through the conversation or a command line (shell history keeps those). Do not ask for it, and do not create or edit these files yourself.

  1. Create a settings file only the user can read:

     ```
     touch ~/.holo-smtp.env && chmod 600 ~/.holo-smtp.env
     ```

  2. Open it in an editor (`${EDITOR:-nano} ~/.holo-smtp.env`) and put in, keeping the quotes around the password:

     ```
     export HOLO_SMTP_HOST=<smtp server, e.g. smtp.example.com>
     export HOLO_SMTP_USER=<sending account>
     export HOLO_SMTP_PASSWORD='<app password — not the login password>'
     ```

     Optional lines, same file: `HOLO_SMTP_PORT` (default 587), `HOLO_SMTP_FROM` (default the user — required when the user name is not an address), `HOLO_SMTP_SECURITY` (`starttls`; `ssl` on port 465; `none` for a local relay without TLS or login), `HOLO_HOST_ALIAS` (default the hostname).

  3. Load it in every shell:

     ```
     echo '[ -f ~/.holo-smtp.env ] && . ~/.holo-smtp.env' >> <startup file>
     ```

  **Restart**: an agent sees only variables from shells started after the change — open a new terminal and start the agent from it; an agent inside an editor needs the editor window reloaded or restarted. Then the user re-runs `/notify-setup` and picks **Send a test mail only**: its `status` check runs in the agent's own shell, the environment `emit` runs in, so `ready: yes` there proves the setup. End here.

- **`ready: no (<another reason>)`** → relay the reason (it names what to set) and end.

- **`ready: yes`** → run `python3 <notify> test` and report its one-line result. On `send failed`, quote the reason and name the likely cause (wrong host / port, an app password is required, or a sandboxed shell that blocks outbound SMTP); the config stays as written.

Close with one line in `conversation_language`: on or off, the recipient, and whether the test mail went out.

## For skills that report events

The calling contract is documented in one place, the script itself: `python3 <notify> --help` (event types, mail shape, config) and `python3 <notify> emit --help` (flags). A caller runs `python3 <notify> emit …` at its event points, free text in single quotes (in double quotes the shell runs what stands in backticks). `emit` always exits 0, writes no file and prints one `notify:` line:

- `notify: off` — not configured. Skip the remaining emits of the run, silently.
- `notify: not sent (…)` — configured but unusable (a setting is missing). Relay the line once and skip the remaining emits of the run; the cause does not change mid-run.
- `notify: send failed (…)` — the attempt failed. Relay the line and keep emitting; the next one may go through.
- `notify: wrong call (…)` — the arguments do not fit. Correct the call and emit again.
