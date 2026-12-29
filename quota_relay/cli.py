"""QuotaRelay command line interface."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .core import ConfigError, Ledger, chat, doctor, load_config, skip_reason
from .presets import PRESETS

DEFAULT_DIR = Path.home() / ".config" / "quota-relay"


def _paths(args) -> tuple[Path, Path]:
    config = Path(args.config) if args.config else DEFAULT_DIR / "config.json"
    ledger = Path(args.ledger) if args.ledger else config.with_name("ledger.json")
    return config, ledger


def cmd_init(args) -> int:
    config, _ = _paths(args)
    if config.exists() and not args.force:
        print(f"config already exists: {config} (use --force to overwrite)")
        return 1
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(
        json.dumps({"providers": PRESETS}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"wrote {config}")
    print("Next: set the API key env vars named in the config, e.g.")
    print("  export COARENA_API_KEY=...   # never write keys into the config file")
    print("Then run: quota-relay status && quota-relay doctor")
    return 0


def cmd_status(args) -> int:
    config, ledger_path = _paths(args)
    providers = load_config(config)
    ledger = Ledger(ledger_path).load()
    today = date.today().isoformat()
    print(f"QuotaRelay status — {today} (local ledger: {ledger_path})")
    print(f"{'provider':<18} {'model':<28} {'today':>12}  state")
    for p in providers:
        usage = ledger.usage(p.name, today)
        quota = f"/{p.daily_token_quota:,}" if p.daily_token_quota else ""
        state = skip_reason(p, ledger) or "ready"
        if p.expires and not p.expired():
            state += f" (expires {p.expires})"
        print(f"{p.name:<18} {p.model:<28} {usage['tokens']:>7,} tok{quota:<8} {state}")
    return 0


def cmd_doctor(args) -> int:
    config, _ = _paths(args)
    providers = load_config(config)
    ok_all = True
    for p in providers:
        if args.provider and p.name != args.provider:
            continue
        ok, detail = doctor(p, full=args.full)
        ok_all = ok_all and ok
        print(f"{'OK ' if ok else 'FAIL'} {p.name}: {detail}")
    return 0 if ok_all else 1


def cmd_chat(args) -> int:
    config, ledger_path = _paths(args)
    providers = load_config(config)
    ledger = Ledger(ledger_path).load()
    prompt = " ".join(args.prompt)
    try:
        result = chat(providers, ledger, prompt,
                      max_tokens=args.max_tokens, only=args.provider)
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 1
    if args.verbose:
        for line in result.attempts:
            print(f"[{line}]", file=sys.stderr)
    print(result.text)
    print(f"\n— via {result.provider} ({result.model}), {result.total_tokens} tokens",
          file=sys.stderr)
    return 0


def cmd_presets(args) -> int:
    print(json.dumps({"providers": PRESETS}, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="quota-relay",
        description="Quota-aware router across free OpenAI-compatible AI APIs.",
    )
    parser.add_argument("--config", help="config path (default ~/.config/quota-relay/config.json)")
    parser.add_argument("--ledger", help="ledger path (default next to config)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="write a starter config from presets")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)

    sub.add_parser("status", help="show today's usage, quota and expiry").set_defaults(func=cmd_status)

    p = sub.add_parser("doctor", help="check provider connectivity")
    p.add_argument("--full", action="store_true", help="send a real 1-token chat probe")
    p.add_argument("--provider", default="")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("chat", help="chat, falling through providers on failure")
    p.add_argument("prompt", nargs="+")
    p.add_argument("--max-tokens", type=int, default=512)
    p.add_argument("--provider", default="", help="use only this provider")
    p.add_argument("-v", "--verbose", action="store_true", help="show routing attempts")
    p.set_defaults(func=cmd_chat)

    sub.add_parser("presets", help="print built-in provider presets as JSON").set_defaults(func=cmd_presets)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
