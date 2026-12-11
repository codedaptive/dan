host: object  # set by bin/codeteam-continue before this file runs: its globals, read at call time


def stopped(team_dir):
    return (team_dir / "HALTED").exists() or (team_dir / "v2" / "down").exists()
