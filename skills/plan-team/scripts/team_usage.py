"""Read subscription windows without submitting a planning prompt or accessing keys."""

import asyncio
import json
import re

from team_clients import custom_endpoint
from team_models import PROVIDERS
from team_runtime import CODEX_AUTH, Unavailable, client_env, client_process, require_subscription, run

# Account status is optional. Slow or unsupported clients must not hold up a meeting.
STATUS_TIMEOUT = 10


def percent(value, *, remaining=False):
    if type(value) not in (int, float):
        raise ValueError("missing usage")
    if not 0 <= value <= (1 if remaining else 100):
        raise ValueError("usage outside window")
    return round(100 * value if remaining else 100 - value, 2)


def record(windows, label, value, *, remaining=False):
    """Keep valid windows even when the client omits or misreports another."""
    try:
        windows[label] = percent(value, remaining=remaining)
    except ValueError:
        pass


async def claude_usage():
    # /usage runs locally with zero turns. Ignore scoped models, tips, costs and account data.
    args = ["claude", "-p", "--output-format", "json", "--safe-mode", "--restricted",
            "--tools", "", "--strict-mcp-config", "--permission-prompts", "none",
            "--no-session-persistence", "--system-prompt-snapshot", "off", "/usage"]
    data = json.loads(await run(args, "", env=client_env("claude")))
    if data.get("num_turns") != 0 or data.get("is_error") or data.get("subtype") != "success":
        raise Unavailable("local usage unavailable")
    windows = {}
    for line in data["result"].splitlines():
        match = re.match(r"^Current (session|week \(all models\)):\s*(\d+(?:\.\d+)?)% used\b", line.strip())
        if match:
            label = "session" if match[1] == "session" else "weekly"
            record(windows, label, float(match[2]))
    return windows


async def codex_usage():
    # Keep stdin open until the matching response. Closing it earlier cancels the request.
    args = ["codex", *CODEX_AUTH, "app-server", "--stdio",
            "--disable", "hooks", "--disable", "plugins", "--disable", "apps"]
    async with client_process(args, env=client_env("codex")) as server:
        async def rpc(method, params, number=None):
            message = {"method": method, "params": params}
            if number is not None:
                message["id"] = number
            server.stdin.write((json.dumps(message) + "\n").encode())
            await server.stdin.drain()
            if number is None:
                return
            while line := await server.stdout.readline():
                response = json.loads(line)
                if response.get("id") == number:
                    return response["result"]
            raise Unavailable("no Codex account response")

        await rpc("initialize", {"clientInfo": {"name": "holo_team", "version": "1.0"}}, 1)
        await rpc("initialized", {})
        limits = (await rpc("account/rateLimits/read", {}, 2))["rateLimits"]
        server.stdin.close()
        await server.communicate()
    windows = {}
    for slot in ("primary", "secondary"):
        window = limits.get(slot)
        if isinstance(window, dict):
            minutes = window.get("windowDurationMins")
            if minutes is None:
                label = slot
            elif type(minutes) is int and 0 < minutes <= 525600:
                label = {300: "5h", 10080: "weekly"}.get(minutes, f"{minutes}m")
            else:
                continue
            record(windows, label, window.get("usedPercent"))
    return windows


async def agy_usage():
    data = json.loads(await run(["agy", "usage", "--json"], "", env=client_env("gemini")))
    if data.get("status") != "SUCCESS":
        raise Unavailable("AGY usage unavailable")
    # Helium and Hydrogen share the Gemini bucket. The top-level 'usage' counts tokens.
    windows = {}
    for group in data["command"]["data"]["groups"]:
        if not isinstance(group, dict) or not isinstance(group.get("buckets"), list):
            continue
        for bucket in group["buckets"]:
            if not isinstance(bucket, dict) or not str(bucket.get("id")).startswith("gemini-"):
                continue
            label = bucket.get("window")
            if label in ("session", "hourly", "5h", "daily", "weekly", "monthly"):
                record(windows, label, bucket.get("remaining_fraction"), remaining=True)
    return windows


async def snapshot(providers=PROVIDERS):
    probes = {"claude": claude_usage, "codex": codex_usage, "gemini": agy_usage}

    async def read(provider):
        await require_subscription(provider)
        return await probes[provider]()

    async def safe_read(provider):
        if provider not in providers or custom_endpoint(provider):
            return None
        try:
            return await asyncio.wait_for(read(provider), STATUS_TIMEOUT) or None
        except (Unavailable, OSError, asyncio.TimeoutError, KeyError, TypeError,
                AttributeError, ValueError, RecursionError, OverflowError):
            return None

    return dict(zip(PROVIDERS, await asyncio.gather(*(safe_read(p) for p in PROVIDERS))))
