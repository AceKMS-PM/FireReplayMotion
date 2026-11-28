"""CLI contract tests — no FFmpeg, no model, no server.

Run from the repo root:
    python3 -m unittest discover -s tests -v
"""
import argparse
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from firemotion import cli  # noqa: E402


def run(func, **kwargs):
    """Call a command with a namespace, returning (exit code, stdout)."""
    args = argparse.Namespace(root=kwargs.pop("root", None), json=True, **kwargs)
    out = io.StringIO()
    with redirect_stdout(out):
        code = func(args)
    return code, out.getvalue()


class TestParser(unittest.TestCase):
    def test_commands_are_stable(self):
        parser = cli.build_parser()
        help_text = parser.format_help()
        for command in ("run", "status", "doctor", "test", "chat", "llm"):
            self.assertIn(command, help_text)

    def test_run_accepts_no_brain(self):
        parser = cli.build_parser()
        args = parser.parse_args(["run", "--no-brain", "--port", "8099"])
        self.assertTrue(args.no_brain)
        self.assertEqual(args.port, 8099)

    def test_llm_use_parses_provider_options(self):
        parser = cli.build_parser()
        args = parser.parse_args([
            "llm", "use", "openai", "--base-url", "http://127.0.0.1:11434/v1",
            "--api-key-env", "OLLAMA_API_KEY",
        ])
        self.assertEqual(args.provider, "openai")
        self.assertEqual(args.base_url, "http://127.0.0.1:11434/v1")
        self.assertEqual(args.api_key_env, "OLLAMA_API_KEY")


class TestStatus(unittest.TestCase):
    def test_empty_root_is_a_valid_project_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, output = run(cli.cmd_status, root=tmp)
        payload = json.loads(output)
        self.assertEqual(code, 0)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["projects"], [])
        self.assertEqual(payload["data"]["outbox"], [])

    def test_project_reports_plan_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "inbox").mkdir()
            (root / "plans").mkdir()
            (root / "outbox").mkdir()
            (root / "inbox" / "clip.mp4").write_bytes(b"")
            (root / "inbox" / "clip.transcript.json").write_text("{}")
            (root / "plans" / "clip.edl.json").write_text(json.dumps({
                "approved": True,
                "result_duration": 12.5,
                "version": 2,
            }))
            code, output = run(cli.cmd_status, root=tmp)
        project = json.loads(output)["data"]["projects"][0]
        self.assertEqual(code, 0)
        self.assertEqual(project["name"], "clip")
        self.assertTrue(project["transcript"])
        self.assertTrue(project["approved"])
        self.assertEqual(project["result_duration_s"], 12.5)
        self.assertEqual(project["version"], 2)


class TestEnvelope(unittest.TestCase):
    def test_failure_is_not_reported_as_ok(self):
        args = argparse.Namespace(json=True, command="doctor", root=None)
        out = io.StringIO()
        with redirect_stdout(out):
            cli._emit(args, {"checks": []}, "", ok=False)
        self.assertFalse(json.loads(out.getvalue())["ok"])


class TestLLMConfig(unittest.TestCase):
    def test_use_none_writes_config_and_needs_no_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, output = run(cli._llm_use, root=tmp, provider="none",
                               model=None, base_url=None, api_key_env=None,
                               port=None, threads=None, ctx=None)
            config = json.loads((Path(tmp) / ".braise" / "config.json").read_text())
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["data"]["provider"], "none")
        self.assertEqual(config["llm"]["provider"], "none")

    def test_local_without_model_is_a_clean_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, output = run(cli._llm_use, root=tmp, provider="local",
                               model=None, base_url=None, api_key_env=None,
                               port=None, threads=None, ctx=None)
        payload = json.loads(output)
        self.assertEqual(code, 3)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "no_model")

    def test_openai_without_base_url_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, output = run(cli._llm_use, root=tmp, provider="openai",
                               model=None, base_url=None, api_key_env=None,
                               port=None, threads=None, ctx=None)
        payload = json.loads(output)
        self.assertEqual(code, 2)
        self.assertEqual(payload["error"]["code"], "no_base_url")

    def test_default_config_does_not_load_a_brain(self):
        cfg = cli.DEFAULT_CONFIG
        self.assertIn(cfg["llm"]["provider"], cli.PROVIDERS)
        self.assertIsNone(cfg["llm"]["model"])
        self.assertFalse(cfg["llm"].get("autostart", False))


if __name__ == "__main__":
    unittest.main()
