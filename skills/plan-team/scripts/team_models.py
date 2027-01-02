"""Default peer selection for independent plans with a shared effort ceiling."""

import re
from dataclasses import dataclass

from team_runtime import Target


PROVIDERS = ("claude", "codex", "gemini")
AGY_LEVELS = ("low", "medium", "high", "xhigh")
COMMON = (*AGY_LEVELS, "max")
LEVELS = ("none", "minimal", *COMMON)
HELIUM = "gemini-helium"
HYDROGEN = "gemini-4-hydrogen"

# AGY uses the family ID plus the resolved effort suffix. Neither available
# subscription family belongs to the light tier.
TIERS = {
    "advanced": {
        "claude": ("claude-opus-5-6", COMMON),
        "codex": ("gpt-6.3-astra", COMMON),
        "gemini": (HELIUM, AGY_LEVELS),
    },
    "standard": {
        "claude": ("claude-sonnet-5-6", COMMON),
        "codex": ("gpt-6.2-sol", COMMON),
        "gemini": (HYDROGEN, AGY_LEVELS),
    },
    "light": {
        "claude": ("claude-haiku-5-5", COMMON),
        "codex": ("gpt-6.1-terra", COMMON),
    },
}


@dataclass(frozen=True)
class _Host:
    provider: str
    tier: str
    model: str
    suffix: str = ""
    context: str = ""


CLAUDE = {"fable": "advanced", "opus": "advanced", "sonnet": "standard", "haiku": "light"}
CODEX = {"astra": "advanced", "sol": "standard", "terra": "light"}
MAJOR = r"[1-9][0-9]?"
MINOR = r"(?:0|[1-9][0-9]?)"

# Both columns of `agy models` identify the session's effort.
AGY_IDS = {}
for tier, family, label in (("advanced", HELIUM, "helium"), ("standard", HYDROGEN, "hydrogen")):
    for key in (family, label, f"gemini {label}"):
        AGY_IDS[key] = _Host("gemini", tier, family)
    for level in AGY_LEVELS:
        host = _Host("gemini", tier, family, suffix=level)
        AGY_IDS[f"{family}-{level}"] = AGY_IDS[f"gemini {label} ({level})"] = host


def _host(model: str) -> _Host | None:
    """Recognize complete family IDs or aliases and reconstruct only safe CLI IDs."""
    if not isinstance(model, str) or not model.isascii() or not model.isprintable():
        return None
    model = model.strip().lower()
    claude = re.fullmatch(
        rf"(?:claude[- ])?({'|'.join(CLAUDE)})(?:[- ]({MAJOR}(?:[-.]{MINOR})?))?( ?\[1m\])?", model)
    if claude:
        family, version, context = claude.groups()
        tier = CLAUDE[family]
        if version:
            name = f"claude-{family}-{version.replace('.', '-')}"
        elif family == "fable":
            name = "claude-fable-5-2"
        else:
            name = TIERS[tier]["claude"][0]
        return _Host("claude", tier, name, context="[1m]" if context else "")
    codex = re.fullmatch(
        rf"(?:gpt(?:[- ]({MAJOR}(?:\.{MINOR})?))?[- ])?({'|'.join(CODEX)})", model)
    if codex:
        version, family = codex.groups()
        tier = CODEX[family]
        name = f"gpt-{version}-{family}" if version else TIERS[tier]["codex"][0]
        return _Host("codex", tier, name)
    return AGY_IDS.get(model)


def host_provider(model: str) -> str | None:
    host = _host(model)
    return host.provider if host else None


def uses_fable(model: str) -> bool:
    host = _host(model)
    return bool(host and host.model.startswith("claude-fable-"))


def resolve(model: str, effort: str | None, providers=PROVIDERS, *,
            allow_fable=False) -> tuple[list[Target], list[str]]:
    """Map the host to authorized peers, rounding unsupported effort down."""
    warnings = []
    host = _host(model)
    if not host:
        return [], ["Unknown initiating model. Supply a recognized --model before dispatch."]
    peers = TIERS[host.tier]
    if effort is None:
        effort = ""
    if isinstance(effort, str) and effort.isascii() and effort.isprintable():
        effort = effort.strip().lower() or host.suffix
        # Use only a single turn's reasoning level, never enable continuous execution.
        effort = {"ultra": "max", "ultracode": "xhigh", "extra high": "xhigh",
                  "persistent": "xhigh"}.get(effort, effort)
    if effort not in LEVELS:
        return [], ["Unknown initiating effort. Supply a recognized --effort before dispatch."]
    ceiling = host.suffix or peers[host.provider][1][-1]
    if LEVELS.index(effort) > LEVELS.index(ceiling):
        effort = ceiling
        warnings.append(f"Initiating model capped at {effort}.")

    targets = []
    eligible = LEVELS[:LEVELS.index(effort) + 1]
    for provider in dict.fromkeys(providers):
        if provider not in PROVIDERS:
            raise ValueError("Unknown provider")
        if provider not in peers:
            warnings.append(f"{provider} skipped. No subscription model at the {host.tier} tier.")
            continue
        name, supported = peers[provider]
        if provider == host.provider:
            if uses_fable(model) and allow_fable is not True:
                warnings.append("Fable may use paid credits. Using Opus without explicit Fable approval.")
            else:
                name = host.model
            name += host.context
        level = next((x for x in reversed(eligible) if x in supported), None)
        if level is None:
            warnings.append(f"{provider} skipped. No supported effort at or below {effort}.")
            continue
        if level != effort:
            warnings.append(f"{provider} effort capped at {level}.")
        if provider == "gemini":
            name = f"{name}-{level}"
        targets.append(Target(provider, name, level))
    return targets, warnings
