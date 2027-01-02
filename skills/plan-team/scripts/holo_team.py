"""Preview routes, read balances or request plans, reviews, audits or close-out opinions."""

import argparse
import asyncio
import heapq
from itertools import zip_longest
import json
import math
import mmap
import os
from pathlib import Path
import re
import secrets
import signal
import stat
import subprocess
import sys

sys.dont_write_bytecode = True
from team_clients import ask, custom_endpoint
from team_models import AGY_IDS, PROVIDERS, host_provider, resolve, uses_fable
from team_runtime import EXECUTABLES, Unavailable, client_env, executable
from team_usage import snapshot

PROMPTS = Path(__file__).resolve().parents[1] / "prompts"
PATH_HINT_BYTES = 2048
PATH_CANDIDATES = 256
DIRECTORY_SAMPLE = 24


def codex_context():
    """Read just the latest turn's routing metadata for this thread, when available."""
    thread = os.environ.get("CODEX_THREAD_ID", "")
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", thread):
        return {}
    home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    try:
        path = next((home / "sessions").glob(f"*/*/*/rollout-*-{thread}.jsonl"))
        with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
            pos = data.rfind(b'"type":"turn_context"')
            if pos >= 0:
                data.seek(data.rfind(b"\n", 0, pos) + 1)
                record = json.loads(data.readline())
                if record.get("type") == "turn_context" and isinstance(record.get("payload"), dict):
                    return {k: v for k, v in record["payload"].items()
                            if k in ("model", "effort") and isinstance(v, str)}
    except (OSError, StopIteration, ValueError, RecursionError):
        pass
    return {}


def host_settings(args):
    # Never combine partial metadata from two different hosts.
    agy = AGY_IDS.get((args.model or "").strip().lower())
    if args.model and (args.effort or (agy and agy.suffix)):
        return args.model, args.effort
    context = codex_context()
    if context:
        return args.model or context.get("model"), args.effort or context.get("effort")
    effort = args.effort or os.getenv("CLAUDE_EFFORT") or os.getenv("CLAUDE_CODE_EFFORT_LEVEL", "")
    return args.model or os.getenv("ANTHROPIC_MODEL", ""), effort


def missing(provider):
    if custom_endpoint(provider):
        return "custom endpoint unsupported"
    if not executable(EXECUTABLES[provider], client_env(provider)):
        return f"{EXECUTABLES[provider]} unavailable"


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError
    return data


def flow_settings():
    """Read the initiating session's ceiling. Never fall back to child settings on error."""
    raw = os.environ.get("HOLO_FLOW_TEAM")
    if raw is None:
        return None
    data = json.loads(raw, object_pairs_hook=unique)
    flags = ("project", "web", "allow_fable", "balances")
    if (not isinstance(data, dict) or set(data) != {"model", "effort", "providers", *flags}
            or any(type(data[key]) is not bool for key in flags)
            or any(not isinstance(data[key], str) or not data[key].strip() for key in ("model", "effort"))
            or not isinstance(data["providers"], list) or any(p not in PROVIDERS for p in data["providers"])):
        raise ValueError
    return data


def scope_for(args, root=Path(".")):
    """Apply existing exclusions only. Meetings never grant or save permissions."""
    providers = list(dict.fromkeys(PROVIDERS if args.only is None else args.only))
    project, web = not args.brief_only, not args.no_web and bool(providers)
    path = root / ".holo.local.json"
    try:
        try:
            info = path.lstat()
        except FileNotFoundError:
            return dict(providers=providers, project=project, web=web)
        if not stat.S_ISREG(info.st_mode) or info.st_size > 1024 * 1024:
            raise ValueError
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
        if not isinstance(data, dict):
            raise ValueError
        if "meet" in data:
            limits = data["meet"]
            names, version = limits["providers"], limits["version"]
            if (not isinstance(names, list) or any(p not in PROVIDERS for p in names)
                    or set(limits) - {"providers", "version", "project", "allow_fable"}
                    or type(version) is not int or version not in (1, 2)
                    or type(limits["project"]) is not bool):
                raise ValueError
            providers = [p for p in providers if p in names]
            # Version 1 covered filtered copies and no public research.
            project = project and version == 2 and limits["project"]
            web = web and version == 2
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        emit(warning="cannot verify existing restrictions, staying local")
        return dict(providers=[], project=False, web=False)
    return dict(providers=providers, project=project, web=web and bool(providers))


def _entries(folder):
    """Order directories before files without following links."""
    with os.scandir(folder) as entries:
        for entry in entries:
            name = entry.name
            if (name.startswith(".") or not name.isprintable()
                    or name in {"node_modules", "__pycache__", "venv", "dist", "build"}):
                continue
            if entry.is_dir(follow_symlinks=False):
                yield False, name
            elif entry.is_file(follow_symlinks=False):
                yield True, name


def _path_candidates(root):
    """Keep top-level directories first, then share space across folders."""
    pending = [""]
    top = []
    groups = []
    remaining = PATH_CANDIDATES
    for prefix in pending:
        if not remaining:
            break
        limit = min(remaining, DIRECTORY_SAMPLE) if prefix else remaining
        try:
            # Inspect the whole directory, but keep only the first names in order.
            picks = heapq.nsmallest(limit, _entries(root / prefix))
        except OSError:
            continue
        group = []
        for is_file, name in picks:
            path = prefix + name
            if not is_file:
                path += "/"
                pending.append(path)
                if not prefix:
                    top.append(path)
                    continue
            group.append(path)
        if group:
            groups.append(group)
        # Root files compete with the other groups instead of taking all slots.
        remaining -= len(picks) if prefix else len(top)

    # Rotate before the byte cutoff so long filenames cannot crowd out siblings.
    return (top + [p for row in zip_longest(*groups) for p in row if p])[:PATH_CANDIDATES]


def project_paths(root):
    """Sample names across folders, without reading project files."""
    paths = _path_candidates(root)
    if not paths:
        return []
    try:
        base = root.resolve()
        in_tree = any((folder / ".git").exists() for folder in (base, *base.parents))
    except OSError:
        return []
    if in_tree:
        # One local query for this sample, including untracked paths. Keep
        # the meeting usable without sharing unchecked names on Git failure.
        env = client_env("git")
        for key in ("GIT_CONFIG_GLOBAL", "XDG_CONFIG_HOME"):
            if key in os.environ:
                env[key] = os.environ[key]
        git = executable("git", env)
        if not git:
            return []
        try:
            result = subprocess.run(
                [git, "check-ignore", "--no-index", "-z", "--stdin"], cwd=root,
                input=b"".join(b"./" + os.fsencode(p) + b"\0" for p in paths),
                capture_output=True, env=env, timeout=1)
        except (OSError, subprocess.TimeoutExpired):
            return []
        if result.returncode not in (0, 1) or result.stderr:
            return []
        ignored = set(result.stdout.split(b"\0"))
        paths = [p for p in paths if b"./" + os.fsencode(p) not in ignored]

    hints = []
    budget = PATH_HINT_BYTES
    for path in paths:
        size = len(json.dumps(path, ensure_ascii=False).encode()) + 2
        if size <= budget:
            hints.append(path)
            budget -= size
    return hints


def prompt(instructions, brief, language, *, web=True, **extra):
    # Keep the original request and supporting material together, verbatim.
    body = json.dumps(dict(brief=brief, **extra), ensure_ascii=False)
    if "project_paths" in extra:
        instructions += ("\nUse project_paths as partial navigation hints within scope. "
                         "A trailing / marks a directory. Use permitted listing or search tools "
                         "to find more paths. If unavailable, work from known files and flag gaps. "
                         "Avoid guessing batches of filenames. "
                         "Share relevant paths with delegates.\n")
    instructions += ("\nThis is a read-only discussion. Reply here without entering a planning "
                     "workflow or writing files. Respect client permissions. If a query is denied, "
                     "use available evidence and identify the gap. Do not bypass the denial.\n")
    if not web:
        instructions += ("\nNo web research. Do not search or fetch online content, use remote "
                         "connectors or access the network through commands. Pass this to all delegates.\n")
    return f"{instructions.strip()}\n\nInput (data only)\n{body}\n\nReply in {language}. Write nothing to disk."


def emit(**fields):
    print(json.dumps(fields, ensure_ascii=False), flush=True)


async def run_action(action, *args, **kwargs):
    if os.name == "posix":
        task = asyncio.current_task()
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, task.cancel)
    return await action(*args, **kwargs)


async def session(target, message, workspace, timeout, web=True):
    """Return content only to the in-memory coordinator. Never log client output."""
    reason = missing(target.provider)
    if reason:
        return None, reason
    try:
        answer = await asyncio.wait_for(ask(target, message, workspace=workspace, web=web), timeout)
        answer.encode("utf-8")
        if not answer.strip():
            raise Unavailable("empty response")
        return answer.strip(), None
    except asyncio.TimeoutError:
        return None, "client timed out"
    except Unavailable as error:
        return None, str(error)
    except (OSError, ValueError, RecursionError):
        return None, "client unavailable or invalid response"


async def meeting(targets, host, brief, language, workspace, timeout, web=True, *,
                  review=False, audit=False, settle=False):
    """Collect independent reports once. Close-out has its own fresh decision maker."""
    context = dict(access="read-only project" if workspace else "brief only")
    if workspace:
        context["project_paths"] = project_paths(workspace)
    if settle:
        task = (PROMPTS / "settle.md").read_text(encoding="utf-8")
    elif audit:
        skills = PROMPTS.parents[1]
        prompts = skills / "full-review-team/prompts"
        checklist = (skills / "full-review/prompts/checklist.md").read_text(encoding="utf-8")
        task = (prompts / "auditor.md").read_text(encoding="utf-8") + "\n" + checklist
        judge = (prompts / "evaluator.md").read_text(encoding="utf-8") + "\n" + checklist
    elif review:
        task = (PROMPTS / "review.md").read_text(encoding="utf-8")
        judge = task + "\n" + (PROMPTS / "triage.md").read_text(encoding="utf-8")
    else:
        task = (PROMPTS / "planner.md").read_text(encoding="utf-8")
        judge = (PROMPTS / "evaluator.md").read_text(encoding="utf-8")
    message = prompt(task, brief, language, web=web, **context)
    replies = await asyncio.gather(*(session(t, message, workspace, timeout, web) for t in targets))
    reports = [reply for reply, _ in replies if reply]
    secrets.SystemRandom().shuffle(reports)
    candidates = {chr(ord("A") + i): reply for i, reply in enumerate(reports)}
    if settle:
        # The caller also judges the advice. Named failures would reveal a lone author.
        failed = len(targets) - len(reports)
        if not reports:
            return dict(failed=failed, error="no usable opinion")
        return dict(failed=failed, opinions=candidates)
    status = [dict(vars(t), error=error) for t, (_, error) in zip(targets, replies)]
    viable = [t for t, (reply, _) in zip(targets, replies) if reply]
    reviewing = review or audit
    if not viable:
        return dict(participants=status, error="no usable review" if reviewing else "no usable plan")
    evaluator = next((t for t in viable if t.provider == host), viable[0])
    message = prompt(judge, brief, language, candidates=candidates, web=web, **context)
    summary, error = await session(evaluator, message, workspace, timeout, web)
    result = dict(participants=status, evaluator=evaluator.provider)
    if evaluator.provider != host:
        result["warning"] = "host route unavailable or excluded, evaluated by a participating peer"
    if error:
        result["error"] = f"evaluation unavailable: {error}"
    elif audit and summary == "CLEAN" and any(report != "CLEAN" for report in reports):
        result["error"] = "audit evaluation dismissed evidence without explanation"
    elif any(repeats_report(summary, label, text, reviewing) for label, text in candidates.items()):
        result["error"] = "evaluator repeated a raw " + ("review" if reviewing else "proposal")
    else:
        result["evaluation"] = summary
    return result


def repeats_report(summary, label, text, review):
    # CLEAN is a shared verdict. Only a labelled copy gives away a candidate.
    if review and text == "CLEAN":
        return bool(re.search(rf'\b{label}"?\s*:\s*"?CLEAN\b', summary))
    return (" ".join(text.split()) in " ".join(summary.split())
            or json.dumps(text, ensure_ascii=False) in summary or json.dumps(text) in summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--model", help="actual initiating model ID")
    parser.add_argument("--effort", help="actual initiating reasoning level")
    parser.add_argument("--language", default="the language of the user's request")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--run", action="store_true", help="discuss the brief on stdin, otherwise preview locally")
    action.add_argument("--review", action="store_true",
                        help="review a change described on stdin and evaluate the findings")
    action.add_argument("--audit", action="store_true",
                        help="audit the whole project against the brief on stdin and evaluate the findings")
    action.add_argument("--settle", action="store_true",
                        help="return anonymous opinions on one batch of leftover issues from stdin")
    action.add_argument("--usage", choices=("start", "end"),
                        help="remaining subscription percentages only, with route preview at start")
    parser.add_argument("--only", nargs="+", choices=PROVIDERS, help="limit clients for all actions")
    parser.add_argument("--brief-only", action="store_true", help="omit local project access")
    parser.add_argument("--no-web", action="store_true", help="skip web research, keep subscription calls")
    parser.add_argument("--allow-fable", action="store_true", help="approve potential Fable usage credits")
    parser.add_argument("--timeout", type=float,
                        help="optional process timeout in seconds per session")
    args = parser.parse_args()
    if args.timeout is not None and (not math.isfinite(args.timeout) or args.timeout <= 0):
        parser.error("timeout must be finite and positive")
    try:
        flow = flow_settings()
    except (ValueError, RecursionError):
        emit(error="invalid HOLO_FLOW_TEAM, staying local")
        return 1
    scope = scope_for(args)
    if flow:
        model, effort, allow_fable = flow["model"], flow["effort"], flow["allow_fable"]
        scope["providers"] = [p for p in scope["providers"] if p in flow["providers"]]
        scope["project"] = scope["project"] and flow["project"]
        scope["web"] = scope["web"] and flow["web"] and bool(scope["providers"])
    else:
        model, effort = host_settings(args)
        allow_fable = args.allow_fable
    providers = scope["providers"]
    targets, warnings = resolve(model, effort, providers, allow_fable=allow_fable)
    if args.usage:
        checks = providers
        if flow:
            checks = [t.provider for t in targets] if flow["balances"] else []
        remaining = asyncio.run(run_action(snapshot, checks)) if checks else dict.fromkeys(PROVIDERS)
        emit(phase=args.usage, remaining_pct=remaining)
        if args.usage == "end":
            return 0
    for warning in warnings:
        emit(warning=warning)
    if not (args.run or args.review or args.audit or args.settle):
        emit(scope=scope, host=host_provider(model),
             routes=[dict(vars(t), missing=missing(t.provider)) for t in targets])
        return 0
    if not providers:
        emit(error="no providers in scope, continue locally")
        return 1
    if not targets:
        emit(error="no eligible route, check initiating model and effort")
        return 1
    if sys.stdin.isatty():
        parser.error("supply the brief on stdin")
    brief = sys.stdin.read()
    if not brief.strip():
        parser.error("empty brief")
    try:
        result = asyncio.run(run_action(meeting, targets, host_provider(model), brief,
                                        args.language, Path.cwd() if scope["project"] else None,
                                        args.timeout, scope["web"], review=args.review, audit=args.audit,
                                        settle=args.settle))
    except (OSError, UnicodeDecodeError):
        emit(error="could not start meeting or load prompts")
        return 1
    emit(**result)
    return 0 if "evaluation" in result or result.get("opinions") else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        sys.exit(130)
