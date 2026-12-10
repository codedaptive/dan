from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ccjin_answer(ccjin: str, words: list[str], folder: Path, env: dict) -> list[dict] | None:
    """The checks list of `<ccjin> <words>` run in folder, or None when it does not start or its answer is not a JSON
    object with a checks list, or has an "error" key. Its exit code is not read: ccjin_has_checks says why."""
    try:
        answer = host.json.loads(host.subprocess.run([ccjin, *words], cwd=folder, env=env, capture_output=True,
                                                     text=True).stdout)
    except (OSError, ValueError):
        return None
    if isinstance(answer, dict) and "error" not in answer and isinstance(answer.get("checks"), list):
        return answer["checks"]
    return None
