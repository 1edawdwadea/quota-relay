"""QuotaRelay core: quota-aware routing across OpenAI-compatible free AI APIs.

Zero dependencies, Python standard library only.
API keys are read from environment variables named in the config
(`api_key_env` holds the variable *name*, never the key itself).
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

COOLDOWN_SECONDS = 600  # skip a provider for 10 min after a failure


class ConfigError(ValueError):
    pass


@dataclass
class Provider:
    name: str
    base_url: str
    model: str
    api_key_env: str = ""
    daily_token_quota: int = 0  # 0 = unknown / unlimited
    expires: str = ""  # YYYY-MM-DD, empty = no expiry
    priority: int = 100
    enabled: bool = True
    notes: str = ""

    @property
    def api_key(self) -> str:
        return os.environ.get(self.api_key_env, "") if self.api_key_env else ""

    def expired(self, today: date | None = None) -> bool:
        if not self.expires:
            return False
        return (today or date.today()).isoformat() > self.expires


def validate_provider(raw: dict, index: int) -> Provider:
    where = f"providers[{index}]"
    if not isinstance(raw, dict):
        raise ConfigError(f"{where} must be an object")
    for key in ("name", "base_url", "model"):
        if not isinstance(raw.get(key), str) or not raw[key].strip():
            raise ConfigError(f"{where}.{key} is required (non-empty string)")
    if not raw["base_url"].startswith(("https://", "http://localhost", "http://127.0.0.1")):
        raise ConfigError(f"{where}.base_url must start with https:// (http only for localhost)")
    quota = raw.get("daily_token_quota", 0)
    if not isinstance(quota, int) or quota < 0:
        raise ConfigError(f"{where}.daily_token_quota must be a non-negative integer")
    expires = raw.get("expires", "")
    if expires:
        try:
            date.fromisoformat(expires)
        except (ValueError, TypeError):
            raise ConfigError(f"{where}.expires must be YYYY-MM-DD")
    # Guard against users pasting a real key into the config file.
    env_name = raw.get("api_key_env", "")
    if env_name and not env_name.replace("_", "").isalnum():
        raise ConfigError(
            f"{where}.api_key_env must be an environment variable NAME "
            f"(e.g. COARENA_API_KEY), never the key itself"
        )
    return Provider(
        name=raw["name"].strip(),
        base_url=raw["base_url"].rstrip("/"),
        model=raw["model"].strip(),
        api_key_env=env_name,
        daily_token_quota=quota,
        expires=expires,
        priority=int(raw.get("priority", 100)),
        enabled=bool(raw.get("enabled", True)),
        notes=str(raw.get("notes", "")),
    )


def load_config(path: Path) -> list[Provider]:
    if not path.exists():
        raise ConfigError(f"config not found: {path} (run `quota-relay init` first)")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ConfigError(f"config is not valid JSON: {e}")
    providers = data.get("providers")
    if not isinstance(providers, list) or not providers:
        raise ConfigError("config.providers must be a non-empty list")
    result = [validate_provider(p, i) for i, p in enumerate(providers)]
    names = [p.name for p in result]
    if len(names) != len(set(names)):
        raise ConfigError("provider names must be unique")
    return sorted(result, key=lambda p: p.priority)


@dataclass
class Ledger:
    """Local daily-usage ledger. Stores counts only, never keys or content."""

    path: Path
    data: dict = field(default_factory=dict)

    def load(self) -> "Ledger":
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                self.data = {}
        return self

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def _day(self, provider: str, today: str) -> dict:
        return self.data.setdefault(today, {}).setdefault(
            provider, {"tokens": 0, "requests": 0, "failures": 0, "cooldown_until": 0}
        )

    def usage(self, provider: str, today: str | None = None) -> dict:
        today = today or date.today().isoformat()
        return self.data.get(today, {}).get(
            provider, {"tokens": 0, "requests": 0, "failures": 0, "cooldown_until": 0}
        )

    def record_success(self, provider: str, tokens: int, today: str | None = None) -> None:
        entry = self._day(provider, today or date.today().isoformat())
        entry["tokens"] += max(tokens, 0)
        entry["requests"] += 1
        entry["failures"] = 0
        entry["cooldown_until"] = 0
        self.save()

    def record_failure(self, provider: str, today: str | None = None, now: float | None = None) -> None:
        entry = self._day(provider, today or date.today().isoformat())
        entry["failures"] += 1
        entry["cooldown_until"] = (now or time.time()) + COOLDOWN_SECONDS
        self.save()


def skip_reason(p: Provider, ledger: Ledger, now: float | None = None) -> str:
    """Return '' if the provider is usable right now, else why it is skipped."""
    if not p.enabled:
        return "disabled"
    if p.expired():
        return f"expired {p.expires}"
    if p.api_key_env and not p.api_key:
        return f"env {p.api_key_env} not set"
    usage = ledger.usage(p.name)
    if p.daily_token_quota and usage["tokens"] >= p.daily_token_quota:
        return "daily quota reached (local ledger)"
    if usage.get("cooldown_until", 0) > (now or time.time()):
        return "cooling down after failure"
    return ""


def _request(url: str, api_key: str, payload: dict | None, timeout: float) -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            **({"Authorization": f"Bearer {api_key}"} if api_key else {}),
        },
        method="POST" if payload is not None else "GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


@dataclass
class ChatResult:
    provider: str
    model: str
    text: str
    total_tokens: int
    attempts: list[str] = field(default_factory=list)


def chat(
    providers: list[Provider],
    ledger: Ledger,
    prompt: str,
    max_tokens: int = 512,
    timeout: float = 60,
    only: str = "",
) -> ChatResult:
    """Try providers in priority order; fall through on any failure."""
    attempts: list[str] = []
    for p in providers:
        if only and p.name != only:
            continue
        reason = skip_reason(p, ledger)
        if reason:
            attempts.append(f"{p.name}: skipped ({reason})")
            continue
        try:
            resp = _request(
                f"{p.base_url}/chat/completions",
                p.api_key,
                {
                    "model": p.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": max_tokens,
                },
                timeout,
            )
            text = resp["choices"][0]["message"]["content"]
            tokens = int(resp.get("usage", {}).get("total_tokens", 0))
        except (OSError, KeyError, IndexError, TypeError, ValueError) as e:
            detail = getattr(e, "code", None) or type(e).__name__
            attempts.append(f"{p.name}: failed ({detail})")
            ledger.record_failure(p.name)
            continue
        ledger.record_success(p.name, tokens)
        attempts.append(f"{p.name}: ok")
        return ChatResult(p.name, p.model, text, tokens, attempts)
    raise RuntimeError("all providers unavailable:\n  " + "\n  ".join(attempts))


def doctor(p: Provider, full: bool = False, timeout: float = 15) -> tuple[bool, str]:
    """Check connectivity; with full=True also send a 1-token chat request."""
    if p.api_key_env and not p.api_key:
        return False, f"env {p.api_key_env} not set"
    try:
        if full:
            _request(
                f"{p.base_url}/chat/completions",
                p.api_key,
                {"model": p.model,
                 "messages": [{"role": "user", "content": "ping"}],
                 "max_tokens": 1},
                timeout,
            )
            return True, "chat ok (1-token probe)"
        resp = _request(f"{p.base_url}/models", p.api_key, None, timeout)
        count = len(resp.get("data", [])) if isinstance(resp, dict) else 0
        return True, f"models endpoint ok ({count} models)"
    except Exception as e:  # noqa: BLE001 - doctor reports, never crashes
        detail = getattr(e, "code", None) or type(e).__name__
        return False, f"failed ({detail})"
