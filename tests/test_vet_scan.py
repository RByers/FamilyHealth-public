import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PATH = Path(__file__).resolve().parent.parent / ".agents/skills/vet-untrusted-code/scan.py"
spec = importlib.util.spec_from_file_location("scan", PATH)
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)

TOKEN_VAR = "CLAUDE_CODE_OAUTH_TOKEN"


class FindCredentials(unittest.TestCase):
    def run_with(self, file_text, env, settings):
        with tempfile.TemporaryDirectory() as home:
            if file_text is not None:
                p = Path(home, ".secrets/claude")
                p.mkdir(parents=True)
                (p / "oauth-token").write_text(file_text)
            if settings is not None:
                Path(home, ".claude").mkdir()
                Path(home, ".claude/settings.json").write_text(settings)
            with mock.patch.dict(os.environ, {"HOME": home}, clear=True), \
                    mock.patch.dict(os.environ, env):
                return scan.find_credentials()

    def test_file_wins(self):
        got = self.run_with("from-file\n", {TOKEN_VAR: "from-env"},
                            '{"env": {"%s": "from-settings"}}' % TOKEN_VAR)
        self.assertEqual(got, {TOKEN_VAR: "from-file"})

    def test_environment_then_settings(self):
        self.assertEqual(self.run_with(None, {TOKEN_VAR: "e"}, '{"env": {"%s": "s"}}' % TOKEN_VAR),
                         {TOKEN_VAR: "e"})
        self.assertEqual(self.run_with("\n", {}, '{"env": {"%s": "s"}}' % TOKEN_VAR), {TOKEN_VAR: "s"})

    def test_none(self):
        self.assertEqual(self.run_with(None, {}, None), {})


class ChildCredentials(unittest.TestCase):
    def test_token_goes_on_a_pipe_not_the_environment(self):
        env, fd = scan.child_credentials({TOKEN_VAR: "secret", "ANTHROPIC_API_KEY": "key"})
        try:
            self.assertNotIn(TOKEN_VAR, env)
            self.assertEqual(env["CLAUDE_CODE_OAUTH_TOKEN_FILE_DESCRIPTOR"], str(fd))
            self.assertEqual(env["ANTHROPIC_API_KEY"], "key")
            self.assertEqual(os.read(fd, 100), b"secret\n")
        finally:
            os.close(fd)

    def test_without_token_no_pipe(self):
        self.assertEqual(scan.child_credentials({"ANTHROPIC_API_KEY": "k"}), ({"ANTHROPIC_API_KEY": "k"}, None))


if __name__ == "__main__":
    unittest.main()
