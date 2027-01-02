#!/usr/bin/env python3
"""holo /flow runner: works through a list of todos, each in fresh Claude Code or Codex sessions.

Per todo
  execute  a new session runs `go` (team mode: `go-team`) and commits
  close    another new session settles what the first one left over, runs the
           project's tests when it changed code, and commits; nothing follows

Commands
  start <plan.json> [--foreground]   check the plan, create the run, start it
  status                             the runs of this repository that matter now
  stop [<run>] [--now]               after the current step, or at once
  resume [<run>]                     go on where the run stopped
  run <run-dir>                      the loop itself (called by `start` / systemd)

One run at a time works in a directory. The main directory of a repository and each
of its worktrees can have one at the same time, but never with the same todo.

plan.json, written by the /flow skill
  repo, branch    the work directory and the branch checked out there
  tool            "claude" or "codex"
  model, effort   inherit omitted values at start, then use the saved pair throughout
  mode            "plain" (default) or "team" for /flow-team
  team            optional limits: providers, project, web, balances, allow_fable
  test_command    the project's full test run, "" when there is none
  log_dir, todo_file, archive_file
                  from `ai_context/skills_config.md` §Activity sources
  red_lines       sentences added to the limits in every prompt
  todos           in order: {"id", "needs": [ids before it], "answers": "..."}
  weekly_stop     optional: share of the weekly usage at which the run stops,
                  default 0.9

A run lives in ~/.local/state/holo/flow/<run-id>/: `state.json` (a stopped,
crashed or rebooted run goes on from it), `REPORT.md` (always up to date),
`runner.log`, per todo the prompts, session streams and test results, and a copy
of this script and its prompts, so a plugin update does not change a running run.

Claude sessions run in the permission mode `auto`; what would need a prompt is
denied. Codex sessions run with full access, without sandbox and approvals: only
the limits in the prompt hold them. Python standard library only. A background
run needs Linux with a systemd user manager.
"""
import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEAM_SOURCE = HERE.parents[1] / "plan-team"
ROOT = Path.home() / ".local/state/holo/flow"
UNITS = Path.home() / ".config/systemd/user"

GIB = 1024 ** 3
DISK_STOP, DISK_START = 3 * GIB, 6 * GIB  # a session is cut off below the first, goes on above the second
IDLE_S = 3 * 3600                         # no output for this long: the session hangs
MAX_NUDGES, MAX_ERRORS = 8, 6
SECTIONS = ("Leftover issues", "For the user")
HOMES = ("CLAUDE_CONFIG_DIR", "CODEX_HOME")   # kept in state.json: a systemd service does not see them

GO_ON = ("Commands and sub-agents you had started no longer run. Look at `git status`, `git log` and this todo's change log to see how far you got, then do the rest. "
         "Before you start any test, look at the results you already have. Everything in the original instruction still holds.")
# The same rule as "Full tests" in skills/go/SKILL.md: a close-out does not read that file, and a long /go session may have lost it.
RETRY = ("Let the output name every test as it finishes, and keep it in a file in the directory `{kept}/`, which outlives the temporary one. Look "
         "there before you start: passes from before still hold. After a failure or an interruption do not start from the beginning. Run only what "
         "failed, what a change since then could affect (also through other modules), what has no confirmed result (in flight included) and what "
         "never started, such as a linter after `&&`, by test ID or in the smallest groups that cover it. A percentage or a last-failed list does not show what is unfinished. "
         "Caused by the environment (port, memory, disk): only the tests it hit, once that works again; not within a few minutes, they stay open. "
         "A retry the command makes by itself is one: record it, no blind repeat on top. The whole suite again only when a fix changes shared "
         "behavior so broadly that the earlier results no longer hold. Write down what ran, what ran again and why, and what was skipped or has no "
         "result; a gap leaves the check open.")
CLOSE_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["archived", "dependents_can_start", "reason", "items"],
    "properties": {
        "archived": {"type": "boolean"},
        "dependents_can_start": {"type": "boolean"},
        "reason": {"type": "string", "description": "one sentence: what was achieved, or why the entry stays open"},
        "items": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["what", "outcome", "detail"],
            "properties": {
                "what": {"type": "string"},
                "outcome": {"type": "string", "enum": ["fixed", "merged", "dropped", "user"]},
                "detail": {"type": "string"}}}}}}

RUN = REPO = None   # the run directory and the work directory
P, S = {}, {}       # plan.json and state.json
_saved = 0.0


# ---------- basics ----------

def now():
    return dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")


def use(run):
    global RUN, REPO
    RUN = Path(run)
    for target, name in ((P, "plan.json"), (S, "state.json")):
        target.clear()
        target.update(json.loads((RUN / name).read_text(encoding="utf-8")))
    REPO = Path(P["repo"])


def write(path, text):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def save(throttle=0):
    global _saved
    if time.time() - _saved >= throttle:
        _saved = time.time()
        write(RUN / "state.json", json.dumps(S, ensure_ascii=False, indent=1))
        write(RUN / "REPORT.md", report())


def log(msg, activity=True):
    """One line in runner.log, usually also what `status` shows as the current activity."""
    msg = " ".join(msg.split())
    if activity:
        S["activity"] = f"{msg} ({now()})"
    with open(RUN / "runner.log", "a", encoding="utf-8") as f:
        f.write(f"[{now()}] {msg}\n")
    save()


def git(*args, cwd=None, check=True):
    r = subprocess.run(["git", "-C", str(cwd or REPO), "-c", "core.quotepath=off", *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


def head():
    return git("rev-parse", "HEAD")


def dirty():
    return git("status", "--porcelain")


def systemctl(*args):
    return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True)


def notify(kind, result, action=""):
    """Mail through holo's notifier; it does nothing unless the user switched mails on."""
    cmd = [sys.executable, str(RUN / "holo_notify.py"), "emit", "--type", kind, "--run-id", S["id"],
           "--phase", "flow", "--result", result, "--agent", "holo /flow", *(["--action", action] if action else [])]
    try:
        r = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, timeout=60)
        log(f"mail {kind}: {r.stdout.strip()}", activity=False)
    except (OSError, subprocess.SubprocessError) as e:
        log(f"mail {kind}: {e!r}", activity=False)


def load_mail_settings():
    """A systemd service does not see the user's shell variables; this run's mails and those of /go need them."""
    f = Path.home() / ".holo-smtp.env"
    if f.exists() and not os.environ.get("HOLO_SMTP_HOST"):
        out = subprocess.run(["sh", "-c", '. "$0"; env -0', str(f)], capture_output=True, text=True).stdout
        os.environ.update(x.split("=", 1) for x in out.split("\0") if x.startswith("HOLO_") and "=" in x)


def child_env():
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CLAUDE", "CODEX", "HOLO_FLOW_TEAM", "HOLO_TEAM_RUNNER"))}
    env.update(S["env"], PATH=S["path"], TMPDIR=S["tmp"], DISABLE_AUTOUPDATER="1",
               BASH_MAX_TIMEOUT_MS=str(3600 * 1000),                      # long test runs
               CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=str(4 * 3600 * 1000))  # `claude -p` waits for background commands
    if team_run():
        for key in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
            env.pop(key, None)
        env["HOLO_FLOW_TEAM"] = json.dumps(team_settings())
        env["HOLO_TEAM_RUNNER"] = str(RUN / "plan-team/scripts/holo_team.py")
    return env


# ---------- waiting and stopping ----------

def halt(reason, action):
    """Stop the run for a reason the user has to know. `resume` goes on from here."""
    write(RUN / "STOP", reason)
    log(f"stopped: {reason}")
    notify("needs_human", reason, action)
    sys.exit(0)


def check_stop():
    if (RUN / "STOP").exists():
        sys.exit(0)


def pause(seconds):
    until = time.time() + seconds
    while time.time() < until:
        check_stop()
        time.sleep(min(30, max(0, until - time.time())))


def wait_until(problem):
    """Wait while problem() names something that is not the run's to solve; tell the user once."""
    told = False
    while True:
        why = problem()
        if not why:
            return
        if not told:
            log(f"waiting: {why}")
            notify("needs_human", f"The run is waiting: {why}", "Solve it; the run goes on by itself.")
            told = True
        pause(60)


def free():
    return min(shutil.disk_usage(p).free for p in (REPO, "/tmp", RUN))


def disk_problem():
    return f"only {free() / GIB:.1f} GiB of disk space left" if free() < DISK_START else ""


def branch_problem():
    return "" if git("branch", "--show-current") == P["branch"] else f"branch `{P['branch']}` is not checked out"


def tree_problem():
    return branch_problem() or ("there are uncommitted changes" if dirty() else "")


def fresh_tmp():
    shutil.rmtree(S["tmp"], ignore_errors=True)
    Path(S["tmp"]).mkdir(mode=0o700, exist_ok=True)


# ---------- the tools the sessions run with ----------
# Everything that differs between them. One more tool: one more class, entered in TOOLS, and its
# environment variables in HOMES and child_env().
#   command()  one turn of a session, the prompt comes on stdin
#   event()    reads a line of the output: `s` gets begun, sid, model; `res` gets ok, text, result, limit
#   problem()  why the tool cannot work in this repository, "" when it can

def show_host_usage():
    return not team_run() or (P["team"]["balances"] and tool().program in P["team"]["providers"])


def usage(week):
    S["usage"] = week
    if week >= P.get("weekly_stop", 0.9):
        reason = f"{week:.0%} of the weekly usage is spent" if show_host_usage() else "execution host reached the weekly limit"
        halt(reason, "/flow resume once the week has been reset.")


def team_run():
    return P.get("mode") == "team"


def go_skill():
    return "go-team" if team_run() else "go"


def team_settings():
    """Expose only routing settings to a session, never the plan or other todos."""
    excluded = S.get("resting", [])
    return dict(P["team"], model=P["model"], effort=P["effort"],
                providers=[p for p in P["team"]["providers"] if p not in excluded])


def balance_line(key):
    if not team_run() or not P["team"]["balances"] or not P["team"]["providers"] or key not in S:
        return ""
    names = {"claude": "Claude", "codex": "Codex", "gemini": "AGY"}

    def show(windows):
        return ", ".join(f"{k} {v:g}%" for k, v in windows.items()) if windows else "unknown"

    label = "latest, before stop" if key == "latest" and S.get("stopped") else key
    return f"Remaining ({label}) · " + " · ".join(
        f"{names[p]} {show(S[key].get(p))}" for p in P["team"]["providers"])


def balance_lines(keys=("opening", "latest")):
    lines = [line for key in keys if (line := balance_line(key))]
    if lines and S.get("resting"):
        lines.append("Weekly limit, peers paused: " + ", ".join(S["resting"]))
    return lines + [""] if lines else []


def refresh_balances():
    """Reuse the last snapshot for the next step. Probe paused peers for resets."""
    if not team_run() or not P["team"]["balances"] or not P["team"]["providers"]:
        return
    env = child_env()
    env["HOLO_FLOW_TEAM"] = json.dumps(dict(P["team"], model=P["model"], effort=P["effort"]))
    try:
        result = subprocess.run([sys.executable, "-B", env["HOLO_TEAM_RUNNER"], "--usage", "end"],
                                cwd=REPO, env=env, text=True, capture_output=True, check=True, timeout=20)
        remaining = json.loads(result.stdout.splitlines()[-1])["remaining_pct"]
    except (OSError, subprocess.SubprocessError, ValueError, IndexError, KeyError):
        remaining = {}
    latest = S["latest"] = {k: remaining.get(k) for k in P["team"]["providers"]}
    S.pop("refreshing_balances", None)
    S.setdefault("opening", latest)
    guard = P.get("weekly_stop", 0.9)
    paused = set(S.get("resting", []))
    for provider, values in latest.items():
        if values and "weekly" in values:
            if (100 - values["weekly"]) / 100 >= guard:
                paused.add(provider)
            else:
                paused.discard(provider)
    S["resting"] = sorted(paused)
    save()
    if tool().program in paused and any(not t["result"] for t in S["todos"]):
        halt("execution host reached the weekly limit", "Resume after the usage window resets.")


class Claude:
    program, prefix, history = "claude", "/holo:", "claude --resume <id>"

    @staticmethod
    def problem(program, repo):
        return ""                      # a missing plugin shows in the first event

    @staticmethod
    def command(t, name, s, schema):
        if not s.get("begun"):
            s["sid"] = str(uuid.uuid4())
        return [S["program"], "-p", "--model", P["model"], *(["--effort", P["effort"]] if P.get("effort") else []),
                "--permission-mode", "auto", "--permission-prompts", "none", "--output-format", "stream-json", "--verbose",
                "-n", f"flow {t['id']} {name}", "--resume" if s.get("begun") else "--session-id", s["sid"],
                "--disallowedTools", "AskUserQuestion", "EnterPlanMode",
                *(["--json-schema", json.dumps(schema)] if schema else [])]

    @staticmethod
    def event(s, res, ev):
        kind = ev.get("type")
        if kind == "system" and ev.get("subtype") == "init":
            s.update(begun=True, model=ev.get("model"))
            save()
            if f"holo:{go_skill()}" not in ev.get("slash_commands", []):
                halt(f"new sessions in this repository do not have the holo plugin (`/holo:{go_skill()}`)",
                     "Install or enable the plugin, then /flow resume.")
        elif kind == "rate_limit_event":
            info = ev.get("rate_limit_info") or {}
            res["limit"] = {"full": info.get("status") == "rejected", "resets": info.get("resetsAt")}
            week = ((info.get("unifiedWindows") or {}).get("seven_day") or {}).get("utilization")
            if week is not None:
                usage(week)
        elif kind == "result":            # can come more than once: the last status counts, no message is lost
            res["ok"] = not ev.get("is_error")
            res["text"] = f"{res['text']}\n\n{ev.get('result') or ''}".strip()
            res["result"] = ev.get("structured_output") or res["result"]


class Codex:
    program, prefix, history = "codex", "$", "codex resume <id>"
    began = looked = 0.0     # this turn, and the last look at the usage

    @staticmethod
    def problem(program, repo):
        if not (Path(repo) / ".agents/skills/go/SKILL.md").exists():
            return "Codex reads the skills from `.agents/skills/`, and there is no `go` in it: /holo:update in Claude Code creates it"
        env = {k: v for k, v in os.environ.items() if not k.startswith("CODEX") or k in HOMES}   # as child_env()
        config = Path(env.get("CODEX_HOME") or Path.home() / ".codex") / "config.toml"
        own = config.exists() and re.search(r"^model_provider\s*=", config.read_text(encoding="utf-8"), re.M)
        if not own and subprocess.run([program, "login", "status"], env=env, capture_output=True).returncode:
            return "`codex` is not logged in (`codex login`)"
        return ""

    @staticmethod
    def command(t, name, s, schema):
        if schema:
            write(RUN / "schema.json", json.dumps(schema))
        Codex.began = Codex.looked = time.time()
        return [S["program"], "exec", *(["resume", s["sid"]] if s.get("begun") else []), "--json", "-m", P["model"],
                *(["--effort", P["effort"]] if P.get("effort") else []), "--dangerously-bypass-approvals-and-sandbox",
                *(["--output-schema", str(RUN / "schema.json")] if schema else []), "-"]

    @staticmethod
    def event(s, res, ev):
        kind, item = ev.get("type") or "", ev.get("item") or {}
        if kind == "thread.started":
            s.update(begun=True, sid=ev.get("thread_id"), model=P["model"])
            save()
        elif kind == "item.completed" and item.get("type") == "agent_message":
            res["last"] = item.get("text") or ""      # what comes before the last one is commentary
        elif kind == "turn.completed":
            res.update(ok=True, text=res.get("last", ""))
            try:
                res["result"] = json.loads(res["text"])
            except ValueError:
                pass
        elif kind in ("turn.failed", "error"):        # an `error` alone can be a reconnect: `turn.completed` corrects it
            error = ev.get("error") if isinstance(ev.get("error"), dict) else ev
            res.update(ok=False, text=str(error.get("message") or ""))
            res["limit"] = Codex.refused(res["text"])
        if s.get("begun") and (kind == "turn.completed" or time.time() - Codex.looked >= 60):
            Codex.looked = time.time()
            week = Codex.week(s["sid"])
            if week is not None:
                usage(week)

    @staticmethod
    def refused(message):
        """The limit a refused turn names: "... usage limit ... try again at [Dec 22nd, 2026] 10:00 AM."."""
        found = re.search(r"usage limit.*try again at (?:(\w{3} \d+)\w\w, (\d{4}) )?(\d+:\d\d [AP]M)", message, re.S)
        if not found:
            return {}
        day = f"{found[1]} {found[2]}" if found[1] else dt.date.today().strftime("%b %d %Y")
        try:
            resets = dt.datetime.strptime(f"{day} {found[3]}", "%b %d %Y %I:%M %p")
        except ValueError:
            return {}
        if not found[1] and resets < dt.datetime.now():
            resets += dt.timedelta(days=1)
        if resets - dt.datetime.now() > dt.timedelta(hours=6):    # longer than the short window: the week is spent
            usage(1.0)
        return {"full": True, "resets": resets.timestamp()}

    @staticmethod
    def week(sid):
        """The share of the weekly limit that is spent. Codex does not print it; it stands in its own record of
        the session. None when that says nothing yet: what is older than this turn may be from before a reset."""
        home = Path(child_env().get("CODEX_HOME") or Path.home() / ".codex")
        try:
            for f in home.glob(f"sessions/*/*/*/rollout-*{sid}*.jsonl"):
                with open(f, "rb") as record:
                    record.seek(max(0, f.stat().st_size - 2 ** 21))
                    lines = record.read().splitlines()[1:]
                for line in reversed(lines):
                    if b'"rate_limits"' not in line:
                        continue
                    entry = json.loads(line)
                    if dt.datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).timestamp() < Codex.began:
                        break
                    limits = entry["payload"]["rate_limits"] or {}
                    for w in (limits.get("primary"), limits.get("secondary")):
                        if w and w["window_minutes"] >= 10000:       # a week has 10080
                            return w["used_percent"] / 100
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:   # its format is Codex's own affair
            log(f"weekly usage not readable: {e!r}", activity=False)
        return None


TOOLS = {"claude": Claude, "codex": Codex}


def tool():
    return TOOLS[P.get("tool") or "claude"]


# ---------- sessions ----------

def folder(t):
    d = RUN / f"{S['todos'].index(t) + 1:02d}-{t['id']}"
    d.mkdir(exist_ok=True)
    return d


def spawn(cmd, **kw):
    for n in range(30):
        try:
            return subprocess.Popen(cmd, cwd=REPO, env=child_env(), text=True, encoding="utf-8", errors="replace",
                                    start_new_session=True, **kw)
        except FileNotFoundError:   # the program is missing for a few seconds while npm updates it
            if n == 29:
                raise
            time.sleep(10)


def end(p):
    """End a process and everything it started."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(p.pid, sig)
            p.wait(20)
        except ProcessLookupError:
            return
        except subprocess.TimeoutExpired:
            pass


def check_team_host(cmd):
    """Use the same subscription check as the peers before starting a paid session."""
    import asyncio
    from team_clients import custom_endpoint
    from team_runtime import CODEX_AUTH, Unavailable, require_subscription

    provider = tool().program
    try:
        if custom_endpoint(provider):
            raise Unavailable("custom execution endpoint")
        asyncio.run(require_subscription(provider, workspace=REPO))
    except (OSError, Unavailable) as error:
        halt(str(error), "Check the host subscription and resume.")
    if provider == "codex":
        cmd[1:1] = [*CODEX_AUTH, "-c", 'model_provider="openai"']


def turn(t, name, prompt, schema):
    """One run of the tool to its exit; continues the session when it began before."""
    s, d = t["sessions"][name], folder(t)
    cmd = tool().command(t, name, s, schema)
    if team_run():
        check_team_host(cmd)
    which = f"session {s['sid']} goes on" if s.get("begun") else "a new session starts"
    log(f"{t['id']} {name}: {which}")
    with open(d / f"{name}.prompts.md", "a", encoding="utf-8") as f:
        f.write(f"\n<!-- {now()} {which} -->\n\n{prompt}\n")
    res = {"ok": False, "text": "", "result": None, "limit": {}, "cut": ""}
    lines, quiet = queue.Queue(), 0
    with open(d / f"{name}.stream.jsonl", "a", encoding="utf-8") as raw, \
            open(d / f"{name}.stderr.log", "a", encoding="utf-8") as err:
        said = err.tell()
        p = spawn(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err)

        def pump():
            for line in p.stdout:
                lines.put(line)
            lines.put(None)

        threading.Thread(target=pump, daemon=True).start()
        try:
            try:
                p.stdin.write(prompt)
                p.stdin.close()
            except BrokenPipeError:
                pass
            while not res["cut"]:
                try:
                    line, quiet = lines.get(timeout=30), 0
                except queue.Empty:
                    line, quiet = "", quiet + 30
                if line is None:      # its output is closed: it exits now
                    try:
                        p.wait(60)
                    except subprocess.TimeoutExpired:
                        pass
                    break
                if free() < DISK_STOP:
                    res["cut"] = "the disk is almost full"
                elif quiet >= IDLE_S:
                    res["cut"] = f"no output for {IDLE_S // 3600} hours"
                if line:
                    raw.write(line)
                    raw.flush()
                    event(s, res, line)
        finally:
            end(p)
    if res["text"]:   # every closing message, a later one often only says "done"
        with open(d / f"{name}.final.md", "a", encoding="utf-8") as f:
            f.write(res["text"] + "\n\n")
    elif not res["ok"]:   # it did not even start: the reason stands in stderr only
        with open(d / f"{name}.stderr.log", encoding="utf-8", errors="replace") as err:
            err.seek(said)
            res["why"] = err.read().replace("\0", "").strip()
    return res


def event(s, res, line):
    try:
        ev = json.loads(line)
    except ValueError:
        return
    if isinstance(ev, dict):
        tool().event(s, res, ev)
    S["seen"] = now()
    save(throttle=60)


def limit_wait(res):
    """Seconds to wait when the usage limit ended the turn, else 0."""
    full = res["limit"].get("full")
    if res["ok"] or not (full or re.search(r"(hit|reached) your .{0,40}limit|usage limit|limit reached",
                                               res["text"], re.I)):
        return 0
    left = (res["limit"].get("resets") or 0) - time.time()
    return min(left + 90, 8 * 86400) if full and left > 0 else 900


def drive(t, name, prompt, check, schema=None):
    """Continue one session until check() passes. Returns (passed, what check() found)."""
    s = t["sessions"].setdefault(name, {"nudges": 0})
    text, errors = prompt, 0
    if s.get("begun"):
        ok, _, found = check({"result": None})
        if ok:                        # the session was through, only the runner was not
            return True, found
        text = f"The runner was restarted and your last turn may have been cut off. {GO_ON} The instruction again:\n\n{prompt}"
    while True:
        wait_until(disk_problem)
        res = turn(t, name, text if s.get("begun") else prompt, schema)
        ok, missing, found = check(res)
        if ok:
            return True, found
        wait = limit_wait(res)
        if wait and not res["cut"]:
            until = (dt.datetime.now() + dt.timedelta(seconds=wait)).strftime("%m-%d %H:%M")
            log(f"{t['id']} {name}: usage limit reached, goes on at {until}")
            pause(wait)
            text = f"The usage limit has been reset. {GO_ON}"
        elif res["cut"] or not res["ok"]:
            errors, why = errors + 1, res["cut"] or res["text"][-300:] or res.get("why", "")[-300:] or "no message"
            if res["cut"]:
                fresh_tmp()
            log(f"{t['id']} {name}: the session broke off ({errors}): {why}")
            text = f"Your last turn broke off ({why}); the temporary directory may have been emptied. {GO_ON}"
            if errors % MAX_ERRORS == 0:
                t["problems"].append(f"{name}: session {s.get('sid') or '(never began)'} kept failing, a new one took over")
                notify("needs_human", f"{t['id']}: sessions keep failing: {why}",
                       "Look at /flow status; the run keeps trying.")
                s.update(begun=False, sid=None)
                prompt += ("\n\n## Taking over\nAn earlier session on this todo broke off. Look at `git status`, `git log`, "
                           "the newest change log and the test results it kept first. Continue its log and its changes; no second log, throw nothing away.")
            pause(min(60 * 2 ** (errors - 1), 1800))
        else:
            errors, s["nudges"] = 0, s["nudges"] + 1
            log(f"{t['id']} {name}: turn over, but {missing}")
            if s["nudges"] > MAX_NUDGES:
                t["problems"].append(f"{name}: not finished after {MAX_NUDGES} reminders: {missing}")
                return False, found
            text = (f"Not finished yet: {missing}. Nobody will answer a question, and commands you had started no longer run. "
                    "Do the rest as instructed and commit it.")


# ---------- when a session is through ----------

def section(text, heading):
    """What stands under `## heading` (all of them, should it occur twice); None without such a heading."""
    body, found, on, fenced = [], False, False, False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        if not fenced and line.startswith("## "):
            on = line[3:].strip().lower().startswith(heading.lower())
            found = found or on
        elif on:
            body.append(line)
    return "\n".join(body).strip() if found else None


def read(path):
    f = REPO / path
    return f.read_text(encoding="utf-8") if f.exists() else ""


def listed(todo_id):
    return f"### [{todo_id}]" in read(P["todo_file"])


def go_check(t):
    def check(res):
        added = git("diff", "--name-only", "--diff-filter=A", f"{t['start']}..HEAD", "--", P["log_dir"]).splitlines()
        # one with a close-out came with a merge, from a run in another directory
        logs = [p for p in added if "**Type**: GO" in read(p) and section(read(p), "Close-out") is None]
        missing = [x for x in [tree_problem()] if x]
        if not logs:
            missing.append("no change log of type GO is committed")
        else:
            text = read(logs[-1])
            if not re.search(r"\*\*Status\*\*: *`?(DONE|BLOCKED)", section(text, "Completed") or ""):
                missing.append(f"{logs[-1]} has no `DONE` or `BLOCKED` under `## Completed`")
            missing += [f"{logs[-1]} has no section `## {h}`" for h in SECTIONS if section(text, h) is None]
        return not missing, "; ".join(missing), logs
    return check


def close_check(t):
    def check(res):
        data, missing = res["result"], [x for x in [tree_problem()] if x]
        if section(read(t["logs"][-1]), "Close-out") is None:
            missing.append(f"{t['logs'][-1]} has no section `## Close-out`")
        if not data:
            missing.append("the structured result is missing")
        elif data["archived"] == listed(t["id"]):
            missing.append(f"the result says archived={str(data['archived']).lower()}, {P['todo_file']} says otherwise")
        return not missing, "; ".join(missing), data
    return check


# ---------- one todo ----------

def fill(name, t, **more):
    text = (RUN / "prompts" / name).read_text(encoding="utf-8")
    limits = (RUN / "prompts/execute.md").read_text(encoding="utf-8").split("## Limits\n", 1)[1].strip()
    values = {"GO": tool().prefix + go_skill() + " {{ID}}", "SKILL": go_skill(),
              "LIMITS": limits, "ID": t["id"], "BRANCH": P["branch"], "TODO": P["todo_file"],
              "ARCHIVE": P["archive_file"], "TMP": S["tmp"],
              "ANSWERS": t["answers"] or "nothing beyond the entry",
              "RED_LINES": "\n".join(f"- {x}" for x in P["red_lines"]), **more}
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def retry_rule(t, name):
    kept = folder(t) / f"{name}-tests"     # not in S["tmp"]: that is emptied after a hang, when the results are needed
    kept.mkdir(exist_ok=True)
    return RETRY.format(kept=kept)


def execute_prompt(t):
    tests = "none in this run; the tests of what you change are enough." if not P.get("test_command") else (
        f"`{P['test_command']}`, for every change, a small one or docs only too. Run it once, where `/go` has its full tests: after the last review fix, "
        f"before the commit. A full run that the entry asks for is this same one. {retry_rule(t, 'execute')} "
        "What stays failed or without a result goes under `## Leftover issues` too.")
    return fill("execute.md", t, TESTS=tests, TEAM=team_prompt("execute"))


def team_prompt(phase):
    if not team_run():
        return ""
    settings = team_settings()
    if not settings["providers"]:
        return "No eligible peers this step. Stay local, cover the work yourself and disclose the gap. No account probes."
    return ((RUN / "prompts" / f"team-{phase}.md").read_text(encoding="utf-8").strip()
            + "\nEffective peer limits and host settings: " + json.dumps(settings))


def close_prompt(t):
    later = [x["id"] for x in S["todos"] if not x["result"] and x is not t]
    tests = "" if not P.get("test_command") else (
        f"**Tests**: when your fixes changed anything but `.md` files, run `{P['test_command']}` once, after the last fix "
        f"and before the commit. Repair what fails, without weakening a test. {retry_rule(t, 'close')} Take back "
        "a fix you cannot get to pass; its leftover becomes **user**. A failure your fixes did not cause is one more "
        "leftover: decide on it as above. So is a test left without a result: **user**. The result goes into `## Close-out` too.")
    return fill("close.md", t, LOG=t["logs"][-1], FINAL=str(folder(t) / "execute.final.md"),
                UPCOMING=", ".join(later) or "none, this is the last one", TESTS=tests, TEAM=team_prompt("close"))


def settle(t, result, reason, usable):
    if t["stage"] != "waiting" and dirty():   # the run's own leftovers must not block the next todo
        name = f"flow {S['id']} {t['id']}: uncommitted changes"
        git("stash", "push", "-u", "-m", name)
        t["problems"].append(f"changes nobody had committed were put into `git stash`: {name}")
    t.update(stage="done", result=result, reason=reason, usable=usable, end=head(), ended=now())
    log(f"{t['id']}: {result}")


def run_todo(t):
    if t["stage"] == "waiting":
        fresh_tmp()
        t.update(stage="execute", start=head(), started=now())
    if t["stage"] == "execute":
        ok, logs = drive(t, "execute", execute_prompt(t), go_check(t))
        t["logs"] = logs
        if not ok:
            return settle(t, "failed", f"the /{go_skill()} session did not get through", False)
        t["stage"] = "close"
        save()
        check_stop()
        refresh_balances()  # final messages may identify issues missing from the log
    ok, data = drive(t, "close", close_prompt(t), close_check(t), CLOSE_SCHEMA)
    if not ok:
        return settle(t, "failed", "the close-out session did not get through", False)
    t["close"] = data
    settle(t, "archived" if data["archived"] else "open", data["reason"], data["dependents_can_start"])


def next_todo():
    done = {t["id"]: t for t in S["todos"] if t["result"]}
    for t in S["todos"]:
        if t["result"]:
            continue
        broken = [n for n in t["needs"] if not done[n]["usable"]]
        if broken:
            settle(t, "skipped", "needs " + ", ".join(broken), False)
        else:
            # changes in the tree are the run's own only when a session of this step has begun
            wait_until(branch_problem if t["stage"] in t["sessions"] else tree_problem)
            if t["stage"] != "waiting" or listed(t["id"]):
                return t
            settle(t, "skipped", f"no entry in {P['todo_file']} any more", f"[{t['id']}]" in read(P["archive_file"]))
        done[t["id"]] = t
    return None


# ---------- report ----------

def meaningful(text):
    return text and (not team_run() or text.strip(" -.*\n").lower() != "none")


def report():
    if S["finished"]:
        state = f"finished {S['finished']}"
    elif S["stopped"]:
        state = f"stopped: {S['stopped']}. `/flow resume` goes on"
    else:
        state = f"running. {S.get('activity', '')}; last sign of life {S.get('seen', 'none')}"

    def cell(x):
        return str(x or "").replace("\n", " ").replace("|", "\\|")

    weekly = ""
    if show_host_usage():
        weekly = f", weekly usage {S['usage']:.0%}" if "usage" in S else ", weekly usage not known yet"
    out = [f"# Flow report: {S['id']}", "", f"**State**: {state}", "",
           f"`{P['repo']}` on `{P['branch']}`, {tool().program}, {P['model']} / {P.get('effort') or 'default effort'}, "
           f"started {S['created']}{weekly}", "",
           "| Todo | Result | In short | Commits | Change log |", "|---|---|---|---|---|"]
    if team_run():
        out[2:2] = ["/flow-team", "", *balance_lines()]
    for t in S["todos"]:
        commits = f"{t['start'][:7]}..{(t.get('end') or '')[:7]}" if t.get("start") else ""
        out.append(f"| {t['id']} | {t['result'] or t['stage']} | {cell(t.get('reason'))} | {commits} | {cell(', '.join(t['logs']))} |")
    problems = [f"- {t['id']}: {p}" for t in S["todos"] for p in t["problems"]]
    if problems:
        out += ["", "**Problems during the run**", "", *problems]

    needs, left = [], []
    for t in S["todos"]:
        items = (t.get("close") or {}).get("items", [])
        texts = [read(p) for p in t["logs"]]
        mine = [x for x in (section(text, "For the user") for text in texts) if meaningful(x)]
        mine += [f"- {i['what']}: {i['detail']}" for i in items if i["outcome"] == "user"]
        if t["result"] in ("open", "failed", "skipped"):
            mine.insert(0, f"**{t['result'].capitalize()}**: {t['reason']}")
        if mine:
            needs += ["", f"### {t['id']}", "", "\n\n".join(mine)]
        body = [x for x in (section(text, "Leftover issues") for text in texts) if meaningful(x)]
        if items:
            body.append("\n".join(["| What | Outcome | Detail |", "|---|---|---|",
                                   *(f"| {cell(i['what'])} | {i['outcome']} | {cell(i['detail'])} |" for i in items)]))
        if body:
            left += ["", f"### {t['id']}", "", "\n\n".join(body)]
    out += ["", "## What needs you", "", "Open questions, decisions taken in your place, and what only a person can do.",
            *(needs or ["", "Nothing so far."])]
    out += ["", "## What was left over, and what became of it", *(left or ["", "Nothing so far."])]
    out += ["", "## Sessions", "", f"`{tool().history}` shows the whole course.", "",
            "| Todo | Step | Session | Model |", "|---|---|---|---|"]
    out += [f"| {t['id']} | {n} | `{s.get('sid')}` | {s.get('model')} |" for t in S["todos"] for n, s in t["sessions"].items()]
    return "\n".join(out) + "\n"


# ---------- commands ----------

def unit(s=S):
    return f"holo-flow-{s['id']}.service"


def git_dir(path):
    """The same for the main directory of a repository and all its worktrees."""
    return git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=path)


def work_dir(path, check=True):
    return git("rev-parse", "--show-toplevel", cwd=path, check=check)


def lock_name(path):
    """For the lock of a directory. The digest keeps `login-page` and `login/page` apart."""
    return f"{path} {hashlib.sha1(path.encode()).hexdigest()[:8]}"


def lock(name):
    """At most one run works in a directory. Returns the open lock file, None when another run holds it."""
    f = open(ROOT / (re.sub(r"\W+", "-", name).strip("-") + ".lock"), "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except BlockingIOError:
        f.close()
        return None


def locked(name):
    f = lock(name)
    if f:
        f.close()
    return f is None


def find(program):
    for _ in range(30):               # missing for a few seconds while npm updates it
        path = shutil.which(program)
        if path:
            return path
        time.sleep(2)
    return None


def prepare_plan(p):
    """Resolve defaults in the initiating session. Resume reads the saved plan verbatim."""
    team = p.get("mode") == "team"
    if not team and (p.get("model") and p.get("effort") and p.get("tool") or not TEAM_SOURCE.is_dir()):
        return
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(TEAM_SOURCE / "scripts"))
    try:
        import holo_team as router
    finally:
        sys.path.pop(0)
    model, effort = router.host_settings(argparse.Namespace(model=None, effort=None))
    level = p.get("effort") or effort
    if not p.get("model") and model:
        target = p.get("tool")
        if target and target != router.host_provider(model):
            routes, _ = router.resolve(model, level, [target])
            if not routes:
                raise ValueError("no matching host model, specify the model and effort")
            model, level = routes[0].model, routes[0].effort
        p["model"] = model
    if level:
        p["effort"] = level
    owner = router.host_provider(p.get("model"))
    if not p.get("tool") and owner:
        p["tool"] = owner
    if not team:
        return
    if owner and owner != p.get("tool"):
        raise ValueError("selected model and execution tool disagree")
    if not p.get("model") or not p.get("effort") or not p.get("tool"):
        raise ValueError("cannot determine the active tool, model and effort, supply missing settings")
    opts = p.get("team", {})
    if not isinstance(opts, dict) or set(opts) - {"providers", "project", "web", "balances", "allow_fable"}:
        raise ValueError("invalid team options")
    providers = opts.get("providers", list(router.PROVIDERS))
    if (not isinstance(providers, list) or any(x not in router.PROVIDERS for x in providers)
            or any(type(v) is not bool for k, v in opts.items() if k != "providers")):
        raise ValueError("invalid provider or team limits")
    limits = dict(providers=list(dict.fromkeys(providers)), project=opts.get("project", True),
                  web=opts.get("web", True), balances=opts.get("balances", True),
                  allow_fable=opts.get("allow_fable", False))
    if router.custom_endpoint(p["tool"]):
        raise ValueError("team execution needs a subscription host without a custom endpoint")
    if router.uses_fable(p["model"]) and not limits["allow_fable"]:
        raise ValueError("the Fable execution host requires explicit approval for possible credits")
    # A new worktree does not carry the ignored exclusions of its source.
    for root in dict.fromkeys([Path.cwd(), Path(p["repo"])]):
        if not limits["providers"]:
            break
        args = argparse.Namespace(only=limits["providers"], brief_only=not limits["project"], no_web=not limits["web"])
        limits.update(router.scope_for(args, root))
    routes, warnings = router.resolve(p["model"], level, limits["providers"], allow_fable=limits["allow_fable"])
    for warning in warnings:
        print(f"team: {warning}", flush=True)
    # A service may lack the initiating session's endpoint overrides.
    limits["providers"] = [r.provider for r in routes if not router.custom_endpoint(r.provider)]
    p["team"] = limits


def plan_errors(p, background):
    keys = ("repo", "branch", "model", "log_dir", "todo_file", "archive_file", "todos")
    bad = [f"`{k}` is missing" for k in keys if not p.get(k)]
    if bad:
        return bad
    text, seen = (Path(p["repo"]) / p["todo_file"]).read_text(encoding="utf-8"), []
    if git("branch", "--show-current", cwd=p["repo"]) != p["branch"]:
        bad.append(f"{p['repo']} is not on branch {p['branch']}")
    if git("status", "--porcelain", cwd=p["repo"]):
        bad.append("the working tree has uncommitted changes")
    if subprocess.run(["git", "check-ignore", "-q", f"{p['log_dir']}/log.md"], cwd=p["repo"]).returncode == 0:
        bad.append(f"git ignores {p['log_dir']}: no session could commit its log, and every todo would count as failed")
    bad += taken(p["repo"], [t["id"] for t in p["todos"]])
    for t in p["todos"]:
        if f"### [{t['id']}]" not in text:
            bad.append(f"{p['todo_file']} has no entry {t['id']}")
        if t["id"] in seen:
            bad.append(f"{t['id']} is listed twice")
        bad += [f"{t['id']} needs {n}, which does not come before it" for n in t.get("needs", []) if n not in seen]
        seen.append(t["id"])
    name = p.get("tool") or "claude"
    if p.get("mode", "plain") not in ("plain", "team"):
        bad.append("mode must be plain or team")
    if (p.get("mode") == "team" and name == "codex"
            and not (Path(p["repo"]) / ".agents/skills/go-team/SKILL.md").is_file()):
        bad.append("Codex needs the go-team mirror in the work directory")
    if name not in TOOLS:
        bad.append(f"`tool` is {name!r}, known are: {', '.join(TOOLS)}")
    elif not bad:
        program = find(TOOLS[name].program)
        problem = TOOLS[name].problem(program, p["repo"]) if program else f"`{TOOLS[name].program}` is not on the PATH"
        bad += [problem] if problem else []
    if background and (not shutil.which("systemctl") or systemctl("show-environment").returncode):
        bad.append("there is no systemd user manager here: only --foreground works")
    return bad


def start(args):
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    if plan.get("repo"):
        plan["repo"] = work_dir(plan["repo"])
        try:
            prepare_plan(plan)
        except (ImportError, ValueError) as e:
            sys.exit(f"not started: {e}")
    ROOT.mkdir(parents=True, exist_ok=True)
    bad = plan_errors(plan, not args.foreground)
    if not bad and locked(lock_name(plan["repo"])):
        bad = ["another run is working in this directory"]
    if bad:
        sys.exit("not started:\n- " + "\n- ".join(bad))
    for _, p, s in newest(plan["repo"]):     # this one takes the place of a run that broke off: no reboot may bring that back
        if s["background"] and not s["finished"] and (p["repo"] == plan["repo"] or any(t["id"] in left(s) for t in plan["todos"])):
            systemctl("disable", unit(s))
    plan.setdefault("red_lines", [])
    project = re.sub(r"[^A-Za-z0-9]+", "-", Path(plan["repo"]).name).strip("-") or "project"
    run_id = project + dt.datetime.now().strftime("-%Y%m%d-%H%M%S")
    run_dir = ROOT / run_id
    run_dir.mkdir()
    shutil.copy(__file__, run_dir / "holo_flow.py")
    shutil.copy(HERE.parents[1] / "notify-setup/scripts/holo_notify.py", run_dir)
    shutil.copytree(HERE.parent / "prompts", run_dir / "prompts")
    if plan.get("mode") == "team":
        for part in ("scripts", "prompts"):
            shutil.copytree(TEAM_SOURCE / part, run_dir / "plan-team" / part,
                            ignore=shutil.ignore_patterns("__pycache__"))
    write(run_dir / "plan.json", json.dumps(plan, ensure_ascii=False, indent=1))
    write(run_dir / "state.json", json.dumps({
        "id": run_id, "created": now(), "background": not args.foreground, "git_dir": git_dir(plan["repo"]),
        "lock": lock_name(plan["repo"]),
        "program": find(TOOLS[plan.get("tool") or "claude"].program), "path": os.environ["PATH"],
        "env": {k: os.environ[k] for k in HOMES if os.environ.get(k)}, "tmp": f"/tmp/hf-{uuid.uuid4().hex[:6]}",
        "finished": None, "stopped": None,
        "todos": [{"id": t["id"], "needs": t.get("needs", []), "answers": t.get("answers", ""), "stage": "waiting",
                   "result": None, "logs": [], "problems": [], "sessions": {}} for t in plan["todos"]]}))
    use(run_dir)
    save()
    if args.foreground:
        return run(run_dir)
    UNITS.mkdir(parents=True, exist_ok=True)
    (UNITS / unit()).write_text(f"""[Unit]
Description=holo /flow {run_id}
StartLimitIntervalSec=3600
StartLimitBurst=20

[Service]
Type=exec
WorkingDirectory={run_dir}
ExecStart={sys.executable} -u {run_dir}/holo_flow.py run {run_dir}
Restart=on-failure
RestartSec=30
OOMPolicy=continue
KillMode=control-group
TimeoutStopSec=60

[Install]
WantedBy=default.target
""", encoding="utf-8")
    systemctl("daemon-reload")
    launch()


def launch():
    """Start the unit, wait for the first sign of work and print the evidence."""
    old, until = S.get("pid"), time.time() + 60
    resumed = "opening" in S
    r = systemctl("enable", "--now", unit())
    if r.returncode:
        sys.exit(f"systemd did not start the run: {r.stderr.strip()}")
    while time.time() < until:
        time.sleep(2)
        use(RUN)
        begun = any(s.get("begun") for t in S["todos"] for s in t["sessions"].values())
        ready = begun and not S.get("refreshing_balances")
        if S.get("pid") != old and (ready or S["stopped"] or S["finished"]):
            break
    time.sleep(3)    # a wrong model shows a moment after the session began
    use(RUN)
    shown = systemctl("show", unit(), "-p", "ActiveState,SubState,MainPID,ControlGroup").stdout
    props = dict(x.split("=", 1) for x in shown.splitlines() if "=" in x)
    linger = subprocess.run(["loginctl", "show-user", str(os.getuid()), "-p", "Linger", "--value"],
                            capture_output=True, text=True).stdout.strip()
    print(f"run:      {S['id']}\nservice:  {props.get('ActiveState')} ({props.get('SubState')}), pid {props.get('MainPID')}, "
          f"runs under systemd, not under this session ({props.get('ControlGroup')})\n"
          f"survives: closing this session: yes; logout and reboot: {'yes' if linger == 'yes' else 'no, `loginctl enable-linger` changes that'}")
    for t in [t for t in S["todos"] if t["sessions"]][-1:]:
        step, s = list(t["sessions"].items())[-1]
        works = f"{tool().program}, model {s['model']}, the skill `{go_skill()}` is there" if s.get("begun") else "no answer yet"
        print(f"session:  {t['id']} {step}, {s.get('sid')}, {works}")
    if S["stopped"]:
        print(f"stopped:  {S['stopped']}")
    keys = ("opening", "latest")
    if resumed:
        keys = ("latest",) if S.get("pid") != old and not S.get("refreshing_balances") else ()
    elif not S["finished"] and S.get("latest") == S.get("opening"):
        keys = ("opening",)
    for line in balance_lines(keys):
        print(line)
    print(f"activity: {S.get('activity')}\nreport:   {RUN / 'REPORT.md'}")


def completed_result(latest):
    count = {r: sum(t["result"] == r for t in S["todos"]) for r in ("archived", "open", "failed", "skipped")}
    summary = ", ".join(f"{n} {r}" for r, n in count.items() if n)
    path = str(RUN / "REPORT.md")
    if latest:
        summary += f". {latest}"
        # Keep the reading and the end of a long path within the notifier's one-line limit.
        room = 500 - len(summary + ". Report: ")
        if len(path) > room:
            path = "…" + path[1 - room:]
    return f"{summary}. Report: {path}"


def run(run_dir):
    use(run_dir)
    held = lock(S["lock"])
    if not held:
        sys.exit("another run is working in this directory")
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, lambda *_: sys.exit(0))
    load_mail_settings()
    if team_run():
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(RUN / "plan-team/scripts"))
        os.environ.update(S["env"], PATH=S["path"])
    S.update(pid=os.getpid(), stopped=None)
    resumed = "opening" in S
    if resumed and S["background"]:
        # Keep the last reading in case of another stop. Launch waits for this runner's reading.
        S["refreshing_balances"] = True
    Path(S["tmp"]).mkdir(mode=0o700, exist_ok=True)   # a reboot empties /tmp
    print(f"run: {S['id']}\nreport: {RUN / 'REPORT.md'}", flush=True)
    try:
        log(f"runner starts, pid {os.getpid()}, {P['branch']} at {head()[:7]}")
        check_stop()
        refresh_balances()
        if line := balance_line("latest" if resumed else "opening"):
            print(line, flush=True)
        while True:
            check_stop()
            t = next_todo()
            if not t:
                break
            run_todo(t)
            refresh_balances()
        S["finished"] = now()
        log("all todos are through")
        latest = balance_line("latest")
        if latest and not S["background"]:
            print(latest, flush=True)
        notify("completed", completed_result(latest))
        shutil.rmtree(S["tmp"], ignore_errors=True)
        if S["background"]:
            systemctl("disable", unit())
            (UNITS / unit()).unlink()
            systemctl("daemon-reload")
    finally:
        if (RUN / "STOP").exists():
            S["stopped"] = (RUN / "STOP").read_text(encoding="utf-8")
            if S["background"]:
                systemctl("disable", unit())   # a reboot must not start it again; `resume` enables it
        log("runner ends", activity=False)


def newest(path):
    """The newest run of every directory of a repository, main directory and worktrees: (run directory, plan, state).
    It has taken the place of the older ones."""
    here, last = git_dir(path), {}
    for d in sorted(ROOT.glob("*/"), key=lambda d: d.name[-15:]):
        if (d / "state.json").exists():
            s = json.loads((d / "state.json").read_text(encoding="utf-8"))
            if s["git_dir"] == here:
                p = json.loads((d / "plan.json").read_text(encoding="utf-8"))
                last[p["repo"]] = d, p, s
    return list(last.values())


def alive(s=S):
    if s["background"]:
        return systemctl("is-active", unit(s)).stdout.strip() in ("active", "activating")
    return locked(s.get("lock") or s["git_dir"])     # a run without `lock`, from an earlier version, locks the repository


def left(s):
    """The todos a run still has to do."""
    return [t["id"] for t in s["todos"] if not t["result"]]


def taken(repo, todos, me=None):
    """What another working run has already: this directory, or a todo it has not given up."""
    bad = []
    for _, p, s in newest(repo):
        if s["id"] == me or s["finished"] or not alive(s):
            continue
        same = [t["id"] for t in s["todos"] if t["id"] in todos and t["result"] not in ("failed", "skipped")]
        if p["repo"] == repo:
            bad.append(f"the run {s['id']} is working in this directory")
        elif same:
            bad.append(f"the run {s['id']} in {p['repo']} already has {', '.join(same)}")
    return bad


def unmerged(s):
    """Whether the work of a finished run stands on some branch, but not on the one of this directory."""
    cwd, end = os.getcwd(), s["todos"][-1].get("end") or ""
    on = git("branch", "--format=%(refname:short)", "--contains", end, cwd=cwd, check=False).splitlines()
    return bool(on) and git("branch", "--show-current", cwd=cwd) not in on


def current():
    """The runs that matter now, the one of this directory first: the newest of every directory, except a finished one that
    was over before the newest of all began and is merged here, and one that cannot go on because its directory is gone.
    A worktree always shows its own."""
    runs, here = newest(os.getcwd()), work_dir(os.getcwd(), check=False)
    if not runs:
        sys.exit("no run of this repository yet")
    began = max(s["created"] for _, _, s in runs)

    def matters(p, s):
        if s["created"] == began or p["repo"] == here and (Path(here) / ".git").is_file():
            return True
        if s["finished"]:
            return s["finished"] > began or unmerged(s)
        return Path(p["repo"]).is_dir() or alive(s)

    return sorted((r for r in runs if matters(*r[1:])), key=lambda r: (r[1]["repo"] == here, r[2]["created"]), reverse=True)


def pick(name, fits):
    """Turn to the run a command is for: the one it names, else the only one it fits. It never guesses between several:
    who started a run in a worktree usually sits in the main directory, so the directory does not tell which one is meant."""
    runs, here = current(), work_dir(os.getcwd(), check=False)
    found = [(d, p, s) for d, p, s in runs if (s["id"] == name if name else fits(d, s))]

    def line(d, p, s):
        how = ("finished" if s["finished"] else "stopped" if s["stopped"] else "broken off" if not alive(s)
               else "stopping" if (d / "STOP").exists() else "working")
        return (f"- {s['id']}: {p['repo']}{' (this directory)' if p['repo'] == here else ''} on {p['branch']}, {how}; "
                f"last: {s.get('activity', 'nothing yet')}")

    if len(found) > 1 or name and not found:
        why = f"{len(found)} runs fit, name one" if found else f"no current run is called {name}"
        sys.exit("\n".join([f"nothing was done: {why}", *(line(*r) for r in found or runs)]))
    meant = (found or runs)[0]
    others = [line(d, p, s) for d, p, s in runs if s is not meant[2] and fits(d, s)]
    if others:
        print("\n".join(["not touched, tell the user:", *others]), flush=True)     # `resume` can replace this process
    use(meant[0])


def status(args):
    for n, (d, _, _) in enumerate(current()):
        use(d)
        print("\n" * bool(n) + report().split("\n## What needs you")[0])
        if not S["finished"] and not S["stopped"] and not alive():
            print(f"**The runner is not working.** `/flow resume` goes on; log: {RUN / 'runner.log'}\n")
        print(f"Report: {RUN / 'REPORT.md'}")


def stop(args):
    pick(args.run, lambda d, s: not s["finished"] and alive(s))
    if S["finished"] or not alive():
        sys.exit(f"the run {S['id']} is not running")
    write(RUN / "STOP", "stopped by the user")
    if not args.now:
        return print(f"the run {S['id']} stops after the current step ({S.get('activity')}); `stop --now` interrupts it")
    if S["background"]:
        systemctl("stop", unit())
    else:
        os.kill(S["pid"], signal.SIGTERM)
    print(f"the run {S['id']} stopped at once; uncommitted work stays in the tree and `resume` goes on in the same session")


def resume(args):
    pick(args.run, lambda d, s: not s["finished"] and ((d / "STOP").exists() or not alive(s)))
    if S["finished"]:
        sys.exit(f"the run {S['id']} is finished")
    if not Path(P["repo"]).is_dir():
        sys.exit(f"the run {S['id']} cannot go on: {P['repo']} is gone")
    if not alive():
        bad = taken(P["repo"], left(S), S["id"])
        for _, p, s in newest(P["repo"]) if not args.run else []:     # the user may have given this one up for a later one
            done = [t["id"] for t in s["todos"] if t["id"] in left(S) and t["result"] == "archived"]
            if done and s["created"] > S["created"]:
                bad.append(f"the run {s['id']} has done {', '.join(done)} since, on {p['branch']}; "
                           f"`resume {S['id']}` goes on all the same")
        if bad:
            sys.exit("not resumed:\n- " + "\n- ".join(bad))
    (RUN / "STOP").unlink(missing_ok=True)
    if alive():
        return print(f"the run {S['id']} is still working and goes on")
    if not S["background"]:   # in the run's own copy too: a plugin update must not change it
        os.execv(sys.executable, [sys.executable, "-u", str(RUN / "holo_flow.py"), "run", str(RUN)])
    launch()


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = a.add_subparsers(dest="command", required=True)
    for name, func in (("start", start), ("status", status), ("stop", stop), ("resume", resume), ("run", None)):
        p = sub.add_parser(name)
        p.set_defaults(func=func or (lambda args: run(args.run_dir)))
        if name == "start":
            p.add_argument("plan")
            p.add_argument("--foreground", action="store_true")
        elif name in ("stop", "resume"):
            p.add_argument("run", nargs="?", help="its name; not needed while only one run can be meant")
            if name == "stop":
                p.add_argument("--now", action="store_true")
        elif name == "run":
            p.add_argument("run_dir")
    args = a.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
