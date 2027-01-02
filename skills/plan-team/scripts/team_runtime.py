"""Shared transport for /plan-team. Prompts travel through pipes, never command arguments."""

import asyncio
import json
import os
from pathlib import Path
import shutil
import signal
import tempfile
from contextlib import asynccontextmanager, nullcontext
from dataclasses import dataclass

# Bound local handshakes independently of the host's planning deadline.
STARTUP_TIMEOUT = 10
EXIT_GRACE = 1


@dataclass(frozen=True)
class Target:
    provider: str
    model: str
    effort: str


class Unavailable(Exception):
    """A safe, short explanation for the host. Never include client output."""


def executable(name, env):
    """Use the same absolute CLI path for previews, login and project sessions."""
    path = shutil.which(name, path=env.get("PATH", ""))
    return path if path and Path(path).is_absolute() else None


class _ClientProtocol(asyncio.subprocess.SubprocessStreamProtocol):
    drain_timer = None

    def connection_made(self, transport):
        self.transport = transport
        super().connection_made(transport)

    def process_exited(self):
        super().process_exited()
        # communicate() can still be waiting for EOF from a wrapper's descendants.
        if self.transport is not None and not self.stdout.at_eof():
            self.drain_timer = asyncio.get_running_loop().call_later(EXIT_GRACE, self.stop)

    def stop(self):
        transport, self.transport = self.transport, None
        if transport is None:
            return
        try:
            if os.name == "posix":
                os.killpg(transport.get_pid(), signal.SIGKILL)
            elif transport.get_returncode() is None:
                transport.kill()
        except ProcessLookupError:
            pass
        for fd in (0, 1):
            transport.get_pipe_transport(fd).close()


@asynccontextmanager
async def client_process(argv, *, env, merge_stderr=False, workspace=None):
    """Use the approved root or a fresh empty directory. Cancel the whole process group."""
    path = executable(argv[0], env)
    if not path:
        raise Unavailable("client executable unavailable")
    directory = nullcontext(workspace) if workspace is not None else tempfile.TemporaryDirectory(
        prefix="holo-team-", dir="/tmp" if os.name == "posix" else None)
    with directory as cwd:
        loop = asyncio.get_running_loop()
        transport, protocol = await loop.subprocess_exec(
            lambda: _ClientProtocol(limit=65536, loop=loop),
            path, *argv[1:], stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT if merge_stderr else asyncio.subprocess.DEVNULL,
            env=env, cwd=cwd,
            start_new_session=os.name == "posix",
        )
        process = asyncio.subprocess.Process(transport, protocol, loop)
        finished = False
        try:
            yield process
            finished = process.returncode is not None and process.stdout.at_eof()
        finally:
            if protocol.drain_timer:
                protocol.drain_timer.cancel()
            if not finished:
                protocol.stop()
                await process.wait()


async def run(argv, payload, *, env, merge_stderr=False, check_init=None, workspace=None):
    async with client_process(argv, env=env, merge_stderr=merge_stderr, workspace=workspace) as process:
        if check_init:
            # Reject the session before writing any part of the approved brief.
            header = await asyncio.wait_for(process.stdout.readline(), STARTUP_TIMEOUT)
            check_init(json.loads(header))
        data, _ = await process.communicate(payload.encode("utf-8"))
        if process.returncode:
            raise Unavailable(f"client exited {process.returncode}")
        return data.decode("utf-8")


EXECUTABLES = {"claude": "claude", "codex": "codex", "gemini": "agy"}
# Use the same credential lookup for login, usage and exec.
CODEX_AUTH = ("-c", 'cli_auth_credentials_store="auto"')


def client_env(provider):
    """Pass only known tool, network and login settings to clients and their shells."""
    names = (
        "HOME", "USER", "SHELL", "SYSTEMROOT", "USERPROFILE",
        "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR",
        "LANG", "LANGUAGE", "LC_ALL", "LC_CTYPE", "LC_MESSAGES", "LC_COLLATE",
        "SSL_CERT_FILE", "SSL_CERT_DIR", "NODE_EXTRA_CA_CERTS", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE",
    )
    proxies = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY")
    specific = {
        "git": (),
        "claude": ("CLAUDE_CONFIG_DIR",),
        "codex": ("CODEX_HOME",),
        "gemini": ("SSH_CLIENT", "SSH_CONNECTION"),
    }
    allowed = (*names, *specific[provider], *proxies, *map(str.lower, proxies))
    env = {k: os.environ[k] for k in allowed if k in os.environ}
    if provider == "claude" and os.getenv("CLAUDE_CODE_RESTRICTED", "").lower() in ("1", "true", "yes", "on"):
        env["CLAUDE_CODE_RESTRICTED"] = "1"
    env["PATH"] = os.pathsep.join(p for p in os.get_exec_path() if Path(p).is_absolute())
    # Keep read-only queries such as git status from refreshing the project index.
    env["GIT_OPTIONAL_LOCKS"] = "0"
    # Avoid downloading missing objects into partial clones during history reads.
    env["GIT_NO_LAZY_FETCH"] = "1"
    return env


async def require_subscription(provider, *, workspace=None):
    """Only admit signed-in consumer clients. Never inspect or expose credentials."""
    env = client_env(provider)
    command = {
        "claude": ["--safe-mode", "auth", "status", "--json"],
        "codex": [*CODEX_AUTH, "login", "status"],
        "gemini": ["login", "--status"],
    }[provider]
    try:
        login = run([EXECUTABLES[provider], *command], "", env=env, workspace=workspace,
                    merge_stderr=provider != "claude")
        raw = await asyncio.wait_for(login, STARTUP_TIMEOUT)
        if provider == "claude":
            status = json.loads(raw)
            valid = (isinstance(status, dict) and status.get("loggedIn") is True
                     and status.get("authMethod") == "claude.ai"
                     and status.get("apiProvider") == "firstParty")
        elif provider == "codex":
            valid = "Logged in using ChatGPT" in raw.splitlines()
        else:
            valid = any(line.startswith("Signed in as ") and line.endswith("(Google OAuth).")
                        for line in raw.splitlines())
    except (OSError, ValueError, Unavailable, RecursionError, asyncio.TimeoutError):
        valid = False
    if not valid:
        raise Unavailable(f"{EXECUTABLES[provider]} subscription login not confirmed")
