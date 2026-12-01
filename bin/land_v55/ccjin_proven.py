from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ccjin_proven(team: Team, commit: str, folder: Path) -> dict:
    """The G6 or G8 entry for commit (SPEC-tatertot-stage5 §2 G6, G8, §5.4): `ccjin proven <commit> --json` run in
    folder with the team's integration env, as {"commit", "exit": ccjin's exit code, "checks": [{"check": its id,
    "kind", "level", "verdict", "receipt"}, ...]}. An answer that is not a JSON object with a checks list gives
    {"commit", "exit", "error": one line naming the answer} instead, as does ccjin not being found (exit None). The
    landing or publish that asks goes on whatever the entry says, so this never refuses."""
    ccjin, places = host.find_tool("ccjin")
    if ccjin is None:
        return {"commit": commit, "exit": None, "error": f"ccjin is not on {places[0]} nor in {places[1]}"}
    run = host.subprocess.run([ccjin, "proven", commit, "--json"], cwd=folder, env=host.team_env(team, "integration"),
                              capture_output=True, text=True)
    try:
        answer = host.json.loads(run.stdout)
    except ValueError:
        answer = None
    if not isinstance(answer, dict) or not isinstance(answer.get("checks"), list):
        said = " ".join((run.stdout.strip() or run.stderr.strip()).split())[:300]
        return {"commit": commit, "exit": run.returncode, "error": f"ccjin proven {commit} --json answered: {said}"}
    return {"commit": commit, "exit": run.returncode,
            "checks": [{"check": check.get("id"), "kind": check.get("kind"), "level": check.get("level"),
                        "verdict": check.get("verdict"), "receipt": check.get("receipt")}
                       for check in answer["checks"]]}
