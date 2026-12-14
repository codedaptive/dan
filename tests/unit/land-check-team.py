#!/usr/bin/env python3
"""Unit tests for the landing runner checks, the landing guard row for each history value, and import safety."""

import contextlib
import importlib.machinery
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
from dan.model.jobs import PREFIX as LABEL_PREFIX

SCRIPT = ROOT / "bin" / "codeteam-check-team"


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
    def test_import_does_not_run_team_checks_or_exit(self):
        _, output, exits = load_checker()
        self.assertEqual(output, "")
        self.assertEqual(exits, [])

    def test_ct_is_the_tools_own_checkout(self):
        module, _, _ = load_checker()
        self.assertEqual(module.CT, SCRIPT.resolve().parents[1])

    def test_check_runner_labels(self):
        module, _, _ = load_checker()
        exists = Path.exists
        for name, team in [("link", "x-team"), ("plain", "x")]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "teams").mkdir()
                manifest = root / "teams" / f"{team}.toml"
                if name == "link":
                    (root / "elsewhere").mkdir()
                    manifest.symlink_to(root / "elsewhere" / "x.toml")
                manifest.write_text(f'repo = {json.dumps(str(root))}\nworktree_root = {json.dumps(str(root))}\n'
                                    '[land]\nenabled = true\n')
                calls = []

                def run(args, **kwargs):
                    calls.append(args)
                    out = "git version 2.53.0" if args[-1] == "--version" else ""
                    return SimpleNamespace(returncode=0, stdout=out if kwargs.get("text") else out.encode(), stderr="")

                def path_exists(path):
                    if str(path) in ("/opt/homebrew/bin/git", "/usr/local/bin/git", "/usr/bin/git"):
                        return str(path) == "/usr/bin/git"
                    return exists(path)

                with (patch.object(module, "CT", root), patch.object(module, "HOME", root),
                      patch.object(module, "CATALOG", root),
                      patch("subprocess.run", side_effect=run), patch("pathlib.Path.exists", path_exists),
                      patch("sys.dont_write_bytecode", True), contextlib.redirect_stdout(io.StringIO())):
                    module.check(team)
                self.assertEqual([args[-1].rsplit("/", 1)[-1] for args in calls if args[0] == "launchctl"],
                                 [f"{LABEL_PREFIX}.codeteam-{runner}.x"
                                  for runner in ("land", "recheck", "validate")])

    def test_check_manifest_path_outside_teams(self):
        module, _, _ = load_checker()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "teams-elsewhere" / "x.toml"
            manifest.parent.mkdir()
            repo = root / "selected-repo"
            repo.mkdir()
            manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(root))}\n')
            output = io.StringIO()

            def run(args, **kwargs):
                out = "git version 2.53.0" if args[-1] == "--version" else ""
                return SimpleNamespace(returncode=0, stdout=out if kwargs.get("text") else out.encode(), stderr="")

            with (patch.object(module, "CT", root), patch.object(module, "HOME", root),
                  patch.object(module, "CATALOG", root), patch("subprocess.run", side_effect=run),
                  patch("sys.dont_write_bytecode", True), contextlib.redirect_stdout(output)):
                module.check(str(manifest))
            self.assertIn("== x\n", output.getvalue())
            self.assertIn(f"repo {repo} ()", output.getvalue())

    def test_check_default_team_root(self):
        module, _, _ = load_checker()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "teams").mkdir()
            (root / "teams" / "different-stem.toml").write_text(
                f'product = "p"\nrepo = {json.dumps(str(root))}\n'
            )
            home = root / "devlop" / "p-team" / "team"
            home.mkdir(parents=True)
            (home / "HALTED").touch()
            output = io.StringIO()

            def run(args, **kwargs):
                out = "git version 2.53.0" if args[-1] == "--version" else ""
                return SimpleNamespace(returncode=0, stdout=out if kwargs.get("text") else out.encode(), stderr="")

            with (patch.object(module, "CT", root), patch.object(module, "HOME", root),
                  patch.object(module, "CATALOG", root), patch.dict("os.environ", {"HOME": str(root)}),
                  patch("subprocess.run", side_effect=run), patch("sys.dont_write_bytecode", True),
                  contextlib.redirect_stdout(output)):
                module.check("different-stem")
            self.assertIn("HALTED", output.getvalue())

    def test_check_landing_guard_by_history(self):
        cases = [
            ("ccwuji", False, "guard"),
            ("ccwuji", True, "guard"),
            (None, False, "guard"),
            (None, True, "guard"),
            ("ccwuji", False, "old-git"),
            (None, False, "old-git"),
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
                    self.assertFalse(any("every git on the PATH" in row[1] for row in rows))
                else:
                    guard = [row for row in rows if "landing guard" in row[1]]
                    self.assertEqual(len(guard), 1)
                    ok, _, hint = guard[0]
                    self.assertIs(ok, not installed)
                    self.assertFalse(any("install-hook" in row[2] for row in rows))
                    if installed:
                        self.assertIn("hook.codeteam-land.event", hint)
                        self.assertIn("hook.codeteam-land.command", hint)


if __name__ == "__main__":
    unittest.main()
