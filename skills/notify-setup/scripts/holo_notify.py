#!/usr/bin/env python3
"""holo email notifier — report job events by mail over SMTP.

This file is the single source of truth for the notification contract:
event types, mail shape, config resolution and the calling convention.
Skills that report events call `emit`; `/notify-setup` drives `status`,
`configure` and `test`. Python standard library only.

Contract in short
-----------------
* Opt-in and machine-local. `.holo.local.json` at the MAIN repo root
  (resolved through git, so a linked worktree finds it too) holds
  `{"notify": {"enabled": true, "to": "<address>"}}`. File absent,
  `enabled` false or no recipient = notifications off.
* SMTP settings come from the environment, never from a file:
    HOLO_SMTP_HOST, HOLO_SMTP_USER, HOLO_SMTP_PASSWORD   (required)
    HOLO_SMTP_PORT      default 587
    HOLO_SMTP_FROM      default = HOLO_SMTP_USER
    HOLO_SMTP_SECURITY  starttls | ssl | none   (default: ssl on port
                        465, else starttls; `none` skips TLS and makes
                        user / password optional — local relays only)
    HOLO_HOST_ALIAS     host name shown in the mail (default: hostname)
* Stateless. `emit` creates and modifies no file: no state, no log.
  A failure is one stdout line. Dedupe rides on a deterministic
  event id that is also the mail's Message-ID, so emitting the same
  event twice sends the same message.
* `emit` never fails the caller: it always exits 0, including on bad
  arguments, missing config and SMTP errors, and one send is capped at
  30 seconds in total. Flags: `holo_notify.py emit --help`.
* Free text (`--result`, `--action`) goes in single quotes: in double
  quotes the shell runs whatever stands in backticks or `$(...)`.

Event types (`emit --type`)
---------------------------
  started      the run registered itself (its task record exists)
  phase        the run entered an important phase (`--phase` names it)
  needs_human  the run stopped and waits for a person (`--action` says
               what they must do)
  completed    the run finished and its result is verified and landed
  failed       the run ended without reaching its goal

Events mark state transitions of a run. The end of an assistant reply
is not an event, and it is not completion.

Mail shape
----------
  Subject: [Holo Job] <project> <run_id> <event type>
  Body:    task_id, run_id, event_id, time (with zone), phase, status,
           result, action_required (when given); then best-effort
           host, pid + process_started of the agent process
           (diagnostic only — never a task id), and the caller-reported
           agent / model / effort. Unknown optional fields are omitted.
  Text fields are collapsed to one line and truncated; no log, source
  or secret is ever attached.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import smtplib
import socket
import ssl
import subprocess
import sys
import threading
from datetime import datetime
from email.message import EmailMessage
from email.utils import format_datetime

CONFIG_NAME = ".holo.local.json"
EVENT_TYPES = ("started", "phase", "needs_human", "completed", "failed")
DEFAULT_STATUS = {
    "started": "RUNNING",
    "phase": "RUNNING",
    "needs_human": "WAITING_FOR_HUMAN",
    "completed": "DONE",
    "failed": "BLOCKED",
    "test": "TEST",
}
DEFAULT_PHASE = {"started": "pre", "completed": "ship", "test": "setup"}
SMTP_TIMEOUT = 10   # seconds per network operation
SEND_DEADLINE = 30  # seconds for one whole send, whatever the server does
LIMIT_SHORT = 120  # ids, phase, status
LIMIT_TEXT = 500   # result, action
REQUIRED_ENV = ("HOLO_SMTP_HOST", "HOLO_SMTP_USER", "HOLO_SMTP_PASSWORD")
# Wrappers between this script and the agent process; skipped when
# looking for the process worth reporting.
_WRAPPERS = {
    "sh", "bash", "zsh", "dash", "fish", "ksh", "csh", "tcsh",
    "env", "timeout", "nice", "sudo", "bwrap", "sandbox-exec", "script",
}
_EMAIL_RE = re.compile(r"^[^@\s,<>]+@[^@\s,<>]+\.[^@\s,<>]+$")


class _ArgError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):  # noqa: D401 - argparse hook
        raise _ArgError(message)


# ---------------------------------------------------------------------------
# Config resolution
# ---------------------------------------------------------------------------

def _git(args: list[str], cwd: str | None = None) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=5
        )
        return proc.returncode, proc.stdout.strip()
    except (OSError, ValueError, subprocess.SubprocessError):
        return 127, ""


def main_repo_root(cwd: str | None = None) -> tuple[str, bool]:
    """Return (root, is_git). In a linked worktree this is the MAIN
    worktree's root, because the git-ignored config file exists only
    there. Outside git the current directory is the root.
    """
    cwd = cwd or os.getcwd()
    rc, out = _git(["rev-parse", "--path-format=absolute", "--git-common-dir"], cwd)
    common = out.splitlines()[-1].strip() if rc == 0 and out else ""
    if not os.path.isabs(common):
        # git < 2.31 echoes the unknown option back instead of failing.
        rc, out = _git(["rev-parse", "--git-common-dir"], cwd)
        common = os.path.abspath(os.path.join(cwd, out)) if rc == 0 and out else ""
    common = common.rstrip("/\\")
    if common and os.path.basename(common) == ".git":
        parent = os.path.dirname(common)
        # A bare `.git` with sibling worktrees has no work tree here.
        rc, out = _git(["rev-parse", "--is-inside-work-tree"], parent)
        if rc == 0 and out == "true":
            return parent, True
    rc, out = _git(["rev-parse", "--show-toplevel"], cwd)
    if rc == 0 and out:
        return out, True
    return cwd, False


def load_config(root: str) -> dict:
    """Read the notify block. Never raises."""
    path = os.path.join(root, CONFIG_NAME)
    cfg = {"path": path, "exists": False, "enabled": False, "to": "", "error": ""}
    if not os.path.isfile(path):
        return cfg
    cfg["exists"] = True
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        cfg["error"] = f"cannot read {CONFIG_NAME}: {e}"
        return cfg
    block = data.get("notify") if isinstance(data, dict) else None
    if isinstance(block, dict):
        cfg["enabled"] = block.get("enabled") is True
        to = block.get("to")
        cfg["to"] = to.strip() if isinstance(to, str) else ""
    return cfg


def smtp_settings(env=None) -> dict:
    env = os.environ if env is None else env
    host = (env.get("HOLO_SMTP_HOST") or "").strip()
    user = (env.get("HOLO_SMTP_USER") or "").strip()
    password = env.get("HOLO_SMTP_PASSWORD") or ""
    try:
        port = int(env.get("HOLO_SMTP_PORT") or 587)
    except ValueError:
        port = 587
    security = (env.get("HOLO_SMTP_SECURITY") or "").strip().lower()
    if security not in ("starttls", "ssl", "none"):
        security = "ssl" if port == 465 else "starttls"
    present = {"HOLO_SMTP_HOST": bool(host), "HOLO_SMTP_USER": bool(user),
               "HOLO_SMTP_PASSWORD": bool(password)}
    needed = ("HOLO_SMTP_HOST",) if security == "none" else REQUIRED_ENV
    return {
        "host": host, "port": port, "user": user, "password": password,
        "security": security, "present": present,
        "missing": [n for n in needed if not present[n]],
        "sender": (env.get("HOLO_SMTP_FROM") or "").strip() or user
                  or f"holo@{socket.gethostname()}",
    }


def readiness(cfg: dict, smtp: dict) -> str:
    """Empty string when a mail can be sent; otherwise the reason."""
    if cfg["error"]:
        return cfg["error"]
    if not cfg["exists"] or not cfg["enabled"]:
        return "off"
    if not cfg["to"]:
        return f"no recipient in {CONFIG_NAME}"
    if smtp["missing"]:
        return "missing " + ", ".join(smtp["missing"])
    if "@" not in smtp["sender"]:
        return "HOLO_SMTP_FROM is needed (HOLO_SMTP_USER is not an address)"
    return ""


# ---------------------------------------------------------------------------
# Message building
# ---------------------------------------------------------------------------

def one_line(text: str | None, limit: int) -> str:
    """Collapse to a single line and truncate — keeps pasted logs,
    code blocks and header injection out of the mail."""
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def mask(text: str, secret: str) -> str:
    """Blank out the SMTP password wherever it shows up."""
    if len(secret) >= 4:
        for form in {secret, one_line(secret, len(secret) + 1)}:
            if form:
                text = text.replace(form, "***")
    return text


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "x"


def event_id(run_id: str, etype: str, phase: str, action: str, result: str) -> str:
    eid = f"{run_id}/{etype}/{_slug(phase)}"
    if etype == "needs_human":
        # Several asks can fall in one phase; the ask text tells them apart.
        digest = hashlib.sha1((action or result).encode("utf-8")).hexdigest()[:8]
        eid += f"/{digest}"
    return eid


def agent_process() -> tuple[int, str, str] | None:
    """Best-effort (pid, name, start time) of the nearest ancestor that
    is not a shell / wrapper — normally the agent session process."""
    try:
        pid = os.getppid()
        for _ in range(10):
            if pid <= 1:
                return None
            proc = subprocess.run(["ps", "-o", "ppid=,comm=", "-p", str(pid)],
                                  capture_output=True, text=True, timeout=3)
            parts = proc.stdout.strip().split(None, 1)
            if proc.returncode != 0 or len(parts) < 2:
                return None
            name = os.path.basename(parts[1].strip()).lstrip("-")
            if name not in _WRAPPERS:
                started = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)],
                                         capture_output=True, text=True, timeout=3)
                return pid, name, started.stdout.strip()
            pid = int(parts[0])
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


def build_message(args, cfg: dict, smtp: dict, root: str) -> tuple[EmailMessage, str]:
    now = datetime.now().astimezone()
    secret = smtp["password"]

    def clean(value, limit):
        # Mask before truncating, so a cut can never leave a prefix behind.
        value = one_line(mask(value or "", secret), 1 << 20)
        return one_line(mask(value, secret), limit)

    etype = args.type
    project = clean(args.project or os.path.basename(root.rstrip("/\\")) or "project",
                    LIMIT_SHORT)
    run_id = clean(args.run_id, LIMIT_SHORT)
    task_id = clean(args.task_id, LIMIT_SHORT) or run_id
    phase = clean(args.phase, LIMIT_SHORT) or DEFAULT_PHASE.get(etype, "unknown")
    status = clean(args.status, LIMIT_SHORT) or DEFAULT_STATUS[etype]
    result_full = clean(args.result, 1 << 20)
    action_full = clean(args.action, 1 << 20)
    result = one_line(result_full, LIMIT_TEXT)
    action = one_line(action_full, LIMIT_TEXT)
    eid = event_id(run_id, etype, phase, action_full, result_full)

    lines = [
        f"task_id: {task_id}",
        f"run_id: {run_id}",
        f"event_id: {eid}",
        f"time: {now.isoformat(timespec='seconds')} ({now.tzname()})",
        f"phase: {phase}",
        f"status: {status}",
        f"result: {result or '-'}",
    ]
    if action:
        lines.append(f"action_required: {action}")
    extra = [f"host: {clean(os.environ.get('HOLO_HOST_ALIAS') or socket.gethostname(), LIMIT_SHORT)}"]
    proc = agent_process()
    if proc:
        extra.append(f"pid: {proc[0]} ({proc[1]}; diagnostic only, not a task id)")
        if proc[2]:
            extra.append(f"process_started: {proc[2]} (host local time)")
    for label in ("agent", "model", "effort"):
        value = clean(getattr(args, label), LIMIT_SHORT)
        if value:
            extra.append(f"{label}: {value} (self-reported)")

    msg = EmailMessage()
    msg["Subject"] = f"[Holo Job] {project} {run_id} {etype}"
    msg["From"] = smtp["sender"]
    msg["To"] = cfg["to"]
    msg["Date"] = format_datetime(now)
    digest = hashlib.sha1(f"{project}\n{eid}".encode("utf-8")).hexdigest()
    msg["Message-ID"] = f"<{digest}@holo-notify.local>"
    msg["Auto-Submitted"] = "auto-generated"
    msg["X-Holo-Project"] = project
    msg["X-Holo-Run-Id"] = run_id
    msg["X-Holo-Event-Type"] = etype
    msg["X-Holo-Event-Id"] = eid
    msg.set_content("\n".join(lines) + "\n\n" + "\n".join(extra) + "\n")
    return msg, eid


def send(msg: EmailMessage, smtp: dict) -> None:
    context = ssl.create_default_context()
    # An explicit local name keeps smtplib from a reverse-DNS lookup,
    # which no socket timeout covers.
    local = socket.gethostname() or "localhost"
    if smtp["security"] == "ssl":
        client = smtplib.SMTP_SSL(smtp["host"], smtp["port"], local_hostname=local,
                                  timeout=SMTP_TIMEOUT, context=context)
    else:
        client = smtplib.SMTP(smtp["host"], smtp["port"], local_hostname=local,
                              timeout=SMTP_TIMEOUT)
    try:
        client.ehlo()
        if smtp["security"] == "starttls":
            client.starttls(context=context)
            client.ehlo()
        if smtp["user"] and smtp["password"] and (
            smtp["security"] != "none" or client.has_extn("auth")
        ):
            try:
                client.login(smtp["user"], smtp["password"])
            except UnicodeEncodeError:
                raise ValueError("HOLO_SMTP_USER / HOLO_SMTP_PASSWORD must be "
                                 "ASCII for SMTP login") from None
        client.send_message(msg)
    finally:
        try:
            client.quit()
        except (smtplib.SMTPException, OSError):
            pass


def send_within_deadline(msg: EmailMessage, smtp: dict) -> None:
    """`send`, capped at SEND_DEADLINE in total. The per-operation
    timeout alone lets a slow server stretch one send across every
    step of the dialogue."""
    box: dict = {}

    def work():
        try:
            send(msg, smtp)
        except BaseException as e:  # handed to the caller below
            box["error"] = e

    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    worker.join(SEND_DEADLINE)
    if worker.is_alive():
        raise TimeoutError(f"mail server did not finish within {SEND_DEADLINE}s")
    if "error" in box:
        raise box["error"]


def _reason(exc: BaseException, secret: str = "") -> str:
    return one_line(mask(f"{type(exc).__name__}: {exc}", secret), 200)


def _say(text: str) -> None:
    """Print without ever raising: a closed pipe or an encoding the
    console cannot take must not turn into a non-zero exit."""
    try:
        print(text)
        sys.stdout.flush()
    except Exception:
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def _emit(args) -> str:
    root, _ = main_repo_root()
    cfg, smtp = load_config(root), smtp_settings()
    why = readiness(cfg, smtp)
    if why == "off":
        return "notify: off"
    if why:
        return f"notify: not sent ({why})"
    msg, eid = build_message(args, cfg, smtp, root)
    if args.dry_run:
        return (f"notify: dry run — nothing sent\nSubject: {msg['Subject']}\n"
                f"Message-ID: {msg['Message-ID']}\n\n{msg.get_content()}").rstrip("\n")
    send_within_deadline(msg, smtp)
    return f"notify: sent {args.type} ({eid}) to {cfg['to']}"


def cmd_emit(args) -> int:
    """Always returns 0."""
    try:
        line = _emit(args)
    except Exception as e:  # never fail the caller
        line = f"notify: send failed ({_reason(e, os.environ.get('HOLO_SMTP_PASSWORD') or '')})"
    _say(line)  # outside the try: a delivered mail is never reported as failed
    return 0


def _ignore_state(root: str, is_git: bool, path: str) -> str:
    """yes | no | tracked | unknown | n/a (not a git repository)."""
    if not is_git:
        return "n/a"
    rc, _ = _git(["ls-files", "--error-unmatch", "--", path], root)
    if rc == 0:
        return "tracked"
    rc, _ = _git(["check-ignore", "-q", "--", path], root)
    return {0: "yes", 1: "no"}.get(rc, "unknown")


def cmd_status(args) -> int:
    root, is_git = main_repo_root()
    cfg, smtp = load_config(root), smtp_settings()
    ignored = _ignore_state(root, is_git, cfg["path"])
    print(f"config: {cfg['path']} ({'found' if cfg['exists'] else 'absent'})")
    print(f"git-ignored: {ignored}" + ("" if is_git else " (not a git repository)"))
    if cfg["error"]:
        print(f"config-error: {cfg['error']}")
    print(f"enabled: {'true' if cfg['enabled'] else 'false'}")
    print(f"recipient: {cfg['to'] or '(none)'}")
    for name in REQUIRED_ENV:  # names only — values are never printed
        state = "set" if smtp["present"][name] else "missing"
        if state == "missing" and name not in smtp["missing"]:
            state += " (not required with HOLO_SMTP_SECURITY=none)"
        print(f"{name}: {state}")
    print(f"smtp: port {smtp['port']}, security {smtp['security']}")
    why = readiness(cfg, smtp)
    print("ready: yes" if not why else f"ready: no ({why})")
    return 0


def cmd_configure(args) -> int:
    root, is_git = main_repo_root()
    path = os.path.join(root, CONFIG_NAME)
    if args.to is not None:
        addresses = [a.strip() for a in args.to.split(",") if a.strip()]
        if not addresses or not all(_EMAIL_RE.match(a) for a in addresses):
            print(f"configure: refused — not a valid address: {args.to!r}")
            return 2
        args.to = ", ".join(addresses)
    ignored = _ignore_state(root, is_git, path)
    if ignored == "tracked":
        print(f"configure: refused — {path} is tracked by git, so the address "
              f"would be committed.\nUntrack it and run again:\n"
              f"git rm --cached {CONFIG_NAME}")
        return 3
    if ignored == "no":
        print(f"configure: refused — {path} is not git-ignored, so the address "
              f"could be committed.\nAdd this line to {os.path.join(root, '.gitignore')} "
              f"and run again:\n*.local.json")
        return 3
    if ignored == "unknown":
        print(f"configure: refused — cannot verify that {path} is git-ignored "
              "(git check-ignore failed here)")
        return 3
    data: dict = {}
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            print(f"configure: refused — existing {CONFIG_NAME} is unreadable ({e}); "
                  "fix or remove it first")
            return 2
        if not isinstance(data, dict):
            print(f"configure: refused — existing {CONFIG_NAME} is not a JSON object")
            return 2
    block = data.get("notify")
    if not isinstance(block, dict):
        block = {}
    if not isinstance(block.get("to"), str):
        block.pop("to", None)
    if args.to is not None:
        block["to"] = args.to
    if args.enable:
        block["enabled"] = True
    elif args.disable:
        block["enabled"] = False
    block.setdefault("enabled", False)
    if block["enabled"] and not block.get("to"):
        print("configure: refused — enabling needs a recipient (--to <address>)")
        return 2
    data["notify"] = block
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
    except OSError as e:
        print(f"configure: refused — cannot write {path} ({e})")
        return 2
    print(f"configure: wrote {path} (enabled: {'true' if block['enabled'] else 'false'}, "
          f"recipient: {block.get('to') or '(none)'})")
    return 0


def cmd_test(args) -> int:
    root, _ = main_repo_root()
    cfg, smtp = load_config(root), smtp_settings()
    why = readiness(cfg, smtp)
    if why:
        print(f"test: not sent ({'notifications are off' if why == 'off' else why})")
        return 1
    args.type = "test"
    args.run_id = "notify-setup-" + datetime.now().astimezone().strftime("%Y-%m-%d_%H%M%S")
    args.task_id = args.phase = args.status = args.action = args.project = None
    args.result = "Test message from /notify-setup. Notifications work on this machine."
    try:
        msg, _ = build_message(args, cfg, smtp, root)
        send_within_deadline(msg, smtp)
    except Exception as e:
        print(f"test: send failed ({_reason(e, smtp['password'])})")
        return 1
    print(f"test: sent to {cfg['to']} via {smtp['host']}:{smtp['port']} — check the inbox")
    return 0


def _add_identity(p) -> None:
    p.add_argument("--agent", help="runtime family, e.g. 'Claude Code' (omit when unknown)")
    p.add_argument("--model", help="model id as the caller knows it (omit when unknown)")
    p.add_argument("--effort", help="reasoning effort (omit unless actually known)")


def build_parser() -> _Parser:
    parser = _Parser(prog="holo_notify.py", description=__doc__,
                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True, parser_class=_Parser)

    emit = sub.add_parser("emit", help="report one event (always exits 0)")
    emit.add_argument("--type", required=True, choices=EVENT_TYPES)
    emit.add_argument("--run-id", required=True, help="id of this run, e.g. the change-log filename stem")
    emit.add_argument("--task-id", help="id of the task the run serves (default: run id)")
    emit.add_argument("--phase", help="current phase (default: pre for started, ship for completed)")
    emit.add_argument("--status", help="status word (default derives from --type)")
    emit.add_argument("--result", help="one-line result; truncated to %d chars" % LIMIT_TEXT)
    emit.add_argument("--action", help="what a person must do, if anything")
    emit.add_argument("--project", help="project name for the subject (default: repo directory name)")
    emit.add_argument("--dry-run", action="store_true", help="print the mail instead of sending it")
    _add_identity(emit)
    emit.set_defaults(func=cmd_emit)

    status = sub.add_parser("status", help="show config + which SMTP variables are set")
    status.set_defaults(func=cmd_status)

    conf = sub.add_parser("configure", help=f"write the notify block of {CONFIG_NAME}")
    switch = conf.add_mutually_exclusive_group()
    switch.add_argument("--enable", action="store_true")
    switch.add_argument("--disable", action="store_true")
    conf.add_argument("--to", help="recipient address (comma-separated for several)")
    conf.set_defaults(func=cmd_configure)

    test = sub.add_parser("test", help="send one test mail with the current config")
    _add_identity(test)
    test.set_defaults(func=cmd_test)
    return parser


def _unglue(argv: list[str]) -> list[str]:
    """Take flags apart that arrived as one argument: zsh does not split an unquoted `$FLAGS`."""
    out = []
    for arg in argv:
        if re.match(r"(emit|--[a-z][a-z-]*)\s", arg):
            try:
                out += shlex.split(arg)
            except ValueError:  # an unpaired quote in the text
                out += arg.split()
        else:
            out.append(arg)
    return out


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    for stream in (sys.stdout, sys.stderr):
        try:  # a console that cannot encode a character must not crash us
            stream.reconfigure(errors="backslashreplace")
        except Exception:
            pass
    parser = build_parser()
    try:
        try:
            args = parser.parse_args(argv)
        except _ArgError:  # only now: a text may itself begin with a flag
            argv = _unglue(argv)
            args = parser.parse_args(argv)
    except _ArgError as e:
        if argv and argv[0] == "emit":
            _say(f"notify: wrong call ({e}) — correct it and emit again")
            return 0
        print(f"holo_notify.py: {e}", file=sys.stderr)
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
