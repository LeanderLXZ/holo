"""Fresh planning clients with optional read access to the working directory."""

import json
import os
from pathlib import Path

from team_runtime import CODEX_AUTH, EXECUTABLES, Target, Unavailable, client_env, require_subscription, run


def _codex_redirected():
    """The built-in provider can still be redirected by user configuration."""
    path = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex") / "config.toml"
    keys = ("openai_base_url", "chatgpt_base_url")
    try:
        raw = path.read_text(encoding="utf-8")
        try:
            import tomllib
        except ImportError:  # Python 3.10 has no standard TOML parser.
            return any(key in raw for key in keys)
        settings = tomllib.loads(raw)
        return any(settings.get(key) for key in keys)
    except FileNotFoundError:
        return False
    except (OSError, ValueError, RecursionError):
        return True


def custom_endpoint(provider: str) -> bool:
    """Skip custom routes before passing the brief to a subscription client."""
    if provider == "codex" and _codex_redirected():
        return True
    endpoints, direct, redirects = {
        "claude": (
            ("ANTHROPIC_BASE_URL",), "https://api.anthropic.com",
            ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_FOUNDRY", "CLAUDE_CODE_USE_VERTEX"),
        ),
        "codex": (
            ("OPENAI_BASE_URL", "OPENAI_API_BASE", "CODEX_BASE_URL"), "https://api.openai.com/v1",
            (),
        ),
        "gemini": (
            ("GOOGLE_GEMINI_BASE_URL", "GEMINI_BASE_URL", "GEMINI_API_BASE_URL"),
            None, ("GOOGLE_GENAI_USE_VERTEXAI",),
        ),
    }[provider]
    for name in endpoints:
        url = os.getenv(name, "").strip()
        if url and url.rstrip("/") != direct:
            return True
    return any(os.getenv(name, "").strip().lower() not in ("", "0", "false") for name in redirects)


async def _claude(target, prompt, workspace, web):
    tools = "Agent"
    if web:
        tools += ",WebSearch,WebFetch"
    if workspace:
        tools += ",Read,Glob,Grep,Bash"
    argv = [
        EXECUTABLES[target.provider], "-p", "--model", target.model, "--effort", target.effort,
        "--output-format", "json", "--safe-mode",
        "--tools", tools,
        "--permission-prompts", "none", "--no-session-persistence", "--system-prompt-snapshot", "off",
    ]
    if not workspace or not web:
        argv.extend(["--strict-mcp-config", "--disallowedTools", "mcp__*"])
    env = client_env(target.provider)
    env.update(CLAUDE_CODE_SUBAGENT_MODEL=target.model, CLAUDE_CODE_EFFORT_LEVEL=target.effort)
    result = json.loads(await run(argv, prompt, env=env, workspace=workspace))
    if (result.get("subtype") != "success" or result.get("is_error")
            or result.get("stop_reason") not in (None, "end_turn")):
        raise Unavailable("incomplete Claude result")
    return result["result"]


async def _codex(target, prompt, workspace, web):
    argv = [
        EXECUTABLES[target.provider], *CODEX_AUTH, "exec", "-c", 'model_provider="openai"',
        "--json", "--model", target.model,
        "--effort", target.effort, "--ephemeral", "--skip-git-repo-check",
        "--no-read-memories", "--subagents", "--disable", "hooks",
    ]
    if not web:
        argv.extend(["--web-search", "disabled"])
    if not workspace or not web:
        argv.extend(["-c", "mcp_servers={}", "--disable", "apps", "--disable", "plugins"])
    if not workspace:
        for feature in ("shell_tool", "unified_exec", "view_image"):
            argv.extend(["--disable", feature])
    data = await run([*argv, "-"], prompt, env=client_env(target.provider), workspace=workspace)
    final = None
    completed = False
    for line in data.split("\n"):
        if not line.strip():
            continue
        event = json.loads(line)
        kind = event["type"]
        if kind in ("turn.failed", "error"):
            raise Unavailable("Codex turn failed")
        if kind == "item.completed" and event["item"]["type"] == "agent_message":
            final = event["item"]["text"]
        if kind == "turn.completed":
            completed = True
    if not completed:
        raise Unavailable("incomplete Codex turn")
    return final


async def _agy(target, prompt, workspace, web):
    # A single unapproved command can end a headless AGY turn.
    deny = ["write_file(*)", "execute_url(*)"]
    if not web:
        deny.append("read_url(*)")
    if not workspace or not web:
        deny.append("mcp(*)")
    if workspace:
        prompt = ("Headless session. Approval requests terminate the turn. In Request Review "
                  "use the native file tools on ordinary project files. Skip run_command "
                  "unless explicitly preapproved by the client. Never probe permissions or "
                  "open .git internals. Report unavailable Git evidence and still answer. "
                  "Pass these constraints to delegates.\n\n"
                  + prompt)
    else:
        deny += ["read_file(*)", "command(*)"]
    settings = {
        "allowNonWorkspaceAccess": False, "useG1Credits": False,
        "permissions": {"deny": deny},
    }

    # AGY's subscription model ID already includes the effort level.
    def check_init(event):
        if event["event"] != "init" or event["init"].get("model") != target.model:
            raise Unavailable("AGY did not confirm the requested model")
        if event["init"].get("permission_mode") not in ("request-review", "strict", "proceed-in-sandbox"):
            raise Unavailable("AGY permissions unavailable or unrestricted")
        if workspace and event["init"].get("cwd") != str(workspace):
            raise Unavailable("AGY did not confirm the working directory")

    argv = [
        EXECUTABLES[target.provider], "--no-server",
        "--model", target.model, "--disable-slash-commands",
        "--settings", json.dumps(settings),
        "--input-format", "stream-json", "--output-format", "stream-json",
    ]
    message = json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"
    data = await run(argv, message, env=client_env(target.provider), check_init=check_init,
                     workspace=workspace)
    result = None
    for line in data.split("\n"):
        if not line.strip():
            continue
        event = json.loads(line)
        kind = event["event"]
        if kind in ("init", "error"):
            raise Unavailable("AGY turn failed")
        elif kind == "result":
            if result is not None or not isinstance(event["result"], dict):
                raise Unavailable("unexpected AGY result")
            result = event["result"]
    # num_turns counts user messages. Reads and delegated work are step_update events.
    if (not result or result.get("status") != "SUCCESS"
            or type(result.get("num_turns")) is not int or result["num_turns"] != 1):
        raise Unavailable("incomplete AGY result")
    return result["response"]


async def ask(target: Target, prompt: str, *, workspace: Path | None = None, web: bool = True) -> str:
    client = {"claude": _claude, "codex": _codex, "gemini": _agy}.get(target.provider)
    if not client:
        raise Unavailable("unknown planning client")
    if custom_endpoint(target.provider):
        raise Unavailable("custom endpoint unsupported")
    # Check the same project settings the client will see before sending the brief.
    workspace = workspace.resolve() if workspace else None
    await require_subscription(target.provider, workspace=workspace)
    try:
        answer = await client(target, prompt, workspace, web)
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
        raise Unavailable("malformed client response") from None
    if not isinstance(answer, str) or not answer.strip():
        raise Unavailable("empty client response")
    return answer.strip()
