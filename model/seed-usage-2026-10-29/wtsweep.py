import sys, importlib.machinery, importlib.util
spec = importlib.util.spec_from_loader("ct", importlib.machinery.SourceFileLoader("ct", "/Users/bob/devlop/codeteam/bin/codeteam"))
ct = importlib.util.module_from_spec(spec); spec.loader.exec_module(ct)
t = ct.Team("/Users/bob/devlop/codeteam/teams/moot.toml")
ct.sweep_landed_worktrees(t, ct.load_team(t), dry_run="--go" not in sys.argv)
