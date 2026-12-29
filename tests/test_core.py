import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from quota_relay.core import (  # noqa: E402
    ConfigError, Ledger, Provider, chat, load_config, skip_reason,
    validate_provider,
)


def make_provider(name="a", **kw):
    base = dict(name=name, base_url="https://example.com/v1", model="m1")
    base.update(kw)
    return Provider(**base)


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class TestConfig(unittest.TestCase):
    def test_rejects_key_instead_of_env_name(self):
        with self.assertRaises(ConfigError):
            validate_provider(
                {"name": "x", "base_url": "https://e.com/v1", "model": "m",
                 "api_key_env": "sk-live-1234567890"}, 0)

    def test_rejects_bad_quota_and_url(self):
        with self.assertRaises(ConfigError):
            validate_provider(
                {"name": "x", "base_url": "ftp://e.com", "model": "m"}, 0)
        with self.assertRaises(ConfigError):
            validate_provider(
                {"name": "x", "base_url": "https://e.com/v1", "model": "m",
                 "daily_token_quota": "100"}, 0)

    def test_load_config_sorts_by_priority(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "config.json"
            cfg.write_text(json.dumps({"providers": [
                {"name": "b", "base_url": "https://e.com/v1", "model": "m", "priority": 5},
                {"name": "a", "base_url": "https://e.com/v1", "model": "m", "priority": 1},
            ]}))
            self.assertEqual([p.name for p in load_config(cfg)], ["a", "b"])


class TestRouting(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(Path(self.tmp.name) / "ledger.json").load()

    def tearDown(self):
        self.tmp.cleanup()

    def test_fallback_to_second_provider(self):
        providers = [make_provider("first"), make_provider("second")]
        ok = {"choices": [{"message": {"content": "hello"}}],
               "usage": {"total_tokens": 42}}
        calls = []

        def fake_urlopen(req, timeout=None):
            calls.append(req.full_url)
            if len(calls) == 1:
                raise OSError("boom")
            return FakeResponse(ok)

        with mock.patch("quota_relay.core.urllib.request.urlopen", fake_urlopen):
            result = chat(providers, self.ledger, "hi")
        self.assertEqual(result.provider, "second")
        self.assertEqual(result.text, "hello")
        # ledger updated for the winner, failure recorded for the loser
        self.assertEqual(self.ledger.usage("second")["tokens"], 42)
        self.assertEqual(self.ledger.usage("first")["failures"], 1)

    def test_quota_and_expiry_skip(self):
        p = make_provider("a", daily_token_quota=10)
        self.ledger.record_success("a", 10)
        self.assertIn("quota", skip_reason(p, self.ledger))
        expired = make_provider("b", expires="2020-01-01")
        self.assertIn("expired", skip_reason(expired, self.ledger))

    def test_missing_env_key_skips(self):
        p = make_provider("a", api_key_env="QUOTA_RELAY_TEST_KEY_XYZ")
        os.environ.pop("QUOTA_RELAY_TEST_KEY_XYZ", None)
        self.assertIn("not set", skip_reason(p, self.ledger))

    def test_all_unavailable_raises_with_reasons(self):
        providers = [make_provider("a", expires="2020-01-01")]
        with self.assertRaises(RuntimeError) as ctx:
            chat(providers, self.ledger, "hi")
        self.assertIn("expired", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
