# codechi:test zut
from deck_support import CollectReaderCase, lane_agent, silent_lane_snapshot


class CwdProcessTests(CollectReaderCase):
    def test_collect_matches_work_tools_by_cwd(self):
        wt = self.root / "wt"
        rows = [
            ("ccjin in worktree", "ccjin run v2-tests", f"p5001\nfcwd\nn{wt}\n", False),
            ("ccjin below worktree", "ccjin run v2-tests", f"p5001\nfcwd\nn{wt}/sub\n", False),
            ("ccting serve in worktree",
             "/Applications/Claude.app/Contents/Helpers/disclaimer --pgroup -- /home/fixture/.local/bin/ccting serve --mcp",
             f"p5001\nfcwd\nn{wt}\n", True),
            ("ccting builder in worktree", "/home/fixture/.local/bin/ccting builder", f"p5001\nfcwd\nn{wt}\n", True),
            ("cargo-built ccting serve in worktree", "/x/cargo-target/release/ccting serve --mcp",
             f"p5001\nfcwd\nn{wt}\n", True),
            ("ccjin without cwd", "ccjin run v2-tests", None, True),
            ("shell in worktree", "-zsh", f"p5001\nfcwd\nn{wt}\n", True),
            ("pytest elsewhere", "python3 -m pytest -q v2/tests", "p5001\nfcwd\nn/b/other\n", True),
        ]
        for i, (name, args, lsof_text, stalled) in enumerate(rows):
            with self.subTest(name=name):
                snap = silent_lane_snapshot(self.c, self.root / f"row-{i}", wt,
                                            f"  PID ELAPSED ARGS\n 5001 13:00 {args}\n",
                                            lsof_text=lsof_text)
                self.assertIs(lane_agent(snap)["flags"]["stalled"], stalled)
