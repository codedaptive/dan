#!/usr/bin/env python3
"""Unit tests for the landing runner checks, the landing guard rows by history, and import safety."""

import contextlib
import importlib.machinery
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[2] / "bin" / "codeteam-check-team"


def load_checker():
    loader = importlib.machinery.SourceFileLoader("check_team_under_test", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    output = io.StringIO()
    with (patch("pathlib.Path.home", return_value=Path("/nonexistent-check-team-test-home")),
          patch("pathlib.Path.exists", return_value=False),
          patch("sys.argv", ["check-team", "x"]),
          patch("sys.dont_write_bytecode", True),
          patch("sys.exit") as exit_mock,
          patch("subprocess.run", side_effect=AssertionError("subprocess during import")),
          contextlib.redirect_stdout(output)):
        loader.exec_module(module)
    return module, output.getvalue(), exit_mock.call_args_list


class RunnerChecksTests(unittest.TestCase):
    def test_land_only_running_checks_both_labels_in_order(self):
        module, _, _ = load_checker()
        labels = []

        def running(label):
            labels.append(label)
            return "codeteam-land" in label

        self.assertEqual(module.runner_checks("x", running), [
            (True, "v5: queue-run runs (launchd)", "codeteam-land <m> service install"),
            (False, "v5: recheck-run runs (launchd)", "codeteam-land <m> service install"),
            (False, "v5: validate-run runs (launchd)", "codeteam-land <m> service install"),
        ])
        self.assertEqual(labels, ["com.bob.codeteam-land.x", "com.bob.codeteam-recheck.x", "com.bob.codeteam-validate.x"])

    def test_import_does_not_run_team_checks_or_exit(self):
        _, output, exits = load_checker()
        self.assertEqual(output, "")
        self.assertEqual(exits, [])

    def test_check_landing_guard_by_history(self):
        cases = [
            ("ccwuji", False, "guard"),
            ("ccwuji", True, "guard"),
            (None, False, "guard"),
            ("jj", False, "guard"),
            ("ccwuji", False, "old-git"),
            ("jj", False, "old-git"),
        ]
        module, _, _ = load_checker()
        exists = Path.exists
        for history, installed, check in cases:
            with self.subTest(history=history, installed=installed, check=check), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "teams").mkdir()
                hook = root / "hook"
                hook.touch()
                manifest = f'repo = {json.dumps(str(root))}\nworktree_root = {json.dumps(str(root))}\n[land]\nenabled = true\n'
                if history is not None:
                    manifest += f'history = "{history}"\n'
                (root / "teams" / "x.toml").write_text(manifest)
                rows = []

                def run(args, **kwargs):
                    out = "git version 2.53.0" if args[-1] == "--version" else ""
                    if args[-3:] == ["config", "--get", "hook.codeteam-land.command"]:
                        out = str(hook) if installed else ""
                    if not kwargs.get("text"):
                        out = out.encode()
                    return SimpleNamespace(returncode=0, stdout=out, stderr="")

                def path_exists(path):
                    if str(path) in ("/opt/homebrew/bin/git", "/usr/local/bin/git", "/usr/bin/git"):
                        return str(path) == "/usr/bin/git"
                    return exists(path)

                with (patch.object(module, "CT", root), patch.object(module, "HOME", root),
                      patch.object(module, "CATALOG", root),
                      patch.object(module, "say", side_effect=lambda ok, label, hint="": rows.append((ok, label, hint))),
                      patch("subprocess.run", side_effect=run), patch("pathlib.Path.exists", path_exists),
                      patch("sys.dont_write_bytecode", True), contextlib.redirect_stdout(io.StringIO())):
                    module.check("x")
                if check == "old-git":
                    fixes = [row for row in rows if row[0] is False and "every git on the PATH" in row[1]
                             and "upgrade:" in row[2]]
                    self.assertEqual(bool(fixes), history == "jj")
                else:
                    guard = [row for row in rows if "landing guard" in row[1]]
                    self.assertEqual(len(guard), 1)
                    ok, _, hint = guard[0]
                    self.assertIs(ok, history == "ccwuji" and not installed)
                    if history == "ccwuji":
                        self.assertFalse(any("install-hook" in row[2] for row in rows))
                        if installed:
                            self.assertIn("hook.codeteam-land.event", hint)
                            self.assertIn("hook.codeteam-land.command", hint)
                    else:
                        self.assertIn("codeteam-land <m> install-hook", hint)


if __name__ == "__main__":
    unittest.main()
