"""Offline tests for Antigravity hooks, scratch directory resolution, and fh.py helpers."""
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fh  # noqa: E402


def load_module(name, rel_path):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ag = load_module("ag", ".agents/skills/alphagenome/ag.py")
update_upstream = load_module("update_upstream", ".agents/skills/alphagenome/update_upstream.py")


class AgyHooks(unittest.TestCase):
    def test_hooks_json_schema(self):
        data = json.loads((ROOT / ".agents/hooks.json").read_text(encoding="utf-8"))
        self.assertIn("familyhealth", data)
        handlers = data["familyhealth"]["SessionStart"]
        self.assertIsInstance(handlers, list)
        self.assertTrue(handlers)
        self.assertEqual(handlers[0]["type"], "command")
        self.assertIn("agy-session-start", handlers[0]["command"])

    def test_workspace_resolution_walks_up_from_cwd(self):
        sub = str(ROOT / "tools")
        payload = json.dumps({"cwd": sub, "workspacePaths": ["/nonexistent"]})
        self.assertEqual(fh.agy_hook_workspace(payload), str(ROOT))

    def test_workspace_resolution_falls_back_to_workspace_paths(self):
        payload = json.dumps({"cwd": "/nonexistent", "workspacePaths": [str(ROOT)]})
        self.assertEqual(fh.agy_hook_workspace(payload), str(ROOT))

    def test_workspace_resolution_invalid_json_falls_back_to_root(self):
        self.assertEqual(fh.agy_hook_workspace("not-json"), fh.ROOT)
        self.assertEqual(fh.agy_hook_workspace(""), fh.ROOT)

    def test_cmd_agy_session_start_emits_inject_steps(self):
        fake = mock.Mock(stdout="FamilyHealth mode: admin.\n", stderr="")
        buf = io.StringIO()
        with mock.patch.object(fh.subprocess, "run", side_effect=[fake, mock.Mock(stdout="", stderr="")]) as run_mock, \
                mock.patch("sys.stdout", buf):
            rc = fh.cmd_agy_session_start(json.dumps({"cwd": str(ROOT)}))
        self.assertEqual(rc, 0)
        self.assertEqual(run_mock.call_count, 2)
        out = json.loads(buf.getvalue())
        self.assertEqual(out, {"injectSteps": [{"systemMessage": {"systemMessage": "FamilyHealth mode: admin."}}]})

    def test_scratch_is_in_skip_dirs(self):
        self.assertIn(".scratch", fh.SKIP_DIRS)


class ScratchDir(unittest.TestCase):
    def test_precedence_fh_then_claude_then_repo_scratch(self):
        with tempfile.TemporaryDirectory() as tmp:
            fh_dir = os.path.join(tmp, "fh")
            job_dir = os.path.join(tmp, "job")
            job_tmp = os.path.join(job_dir, "tmp")
            repo = os.path.join(tmp, "repo")
            os.makedirs(fh_dir)
            os.makedirs(job_tmp)
            os.makedirs(os.path.join(repo, ".git"))
            with mock.patch.object(ag, "REPO_ROOT", repo):
                with mock.patch.dict(os.environ, {"FH_SCRATCH_DIR": fh_dir, "CLAUDE_JOB_DIR": job_dir}, clear=True):
                    self.assertEqual(ag.scratch_dir(), fh_dir)
                with mock.patch.dict(os.environ, {"CLAUDE_JOB_DIR": job_dir}, clear=True):
                    self.assertEqual(ag.scratch_dir(), job_tmp)
                with mock.patch.dict(os.environ, {}, clear=True):
                    self.assertEqual(ag.scratch_dir(), os.path.join(repo, ".scratch"))

    def test_update_upstream_shares_ags_scratch_dir(self):
        self.assertEqual(update_upstream.scratch_dir.__code__.co_filename, ag.scratch_dir.__code__.co_filename)


if __name__ == "__main__":
    unittest.main()
