"""Disposable driver for SPEC-promotion-client §5 item 6: <root> <out> <ccwko>."""
import sys
from pathlib import Path

from test_land_shadow_exercise_case import Exercise, StepFailed
from test_land_shadow_exercise_env import environment


def main(argv: list[str], case: type[Exercise] = Exercise) -> int:
    if len(argv) != 3:
        print("usage: <root> <out> <ccwko>", file=sys.stderr)
        return 2
    root, out, ccwko = (Path(word).resolve() for word in argv)
    if (root / "repo").exists():
        print(f"{root} already holds a repo: give a fresh root", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    exercise = case(root, out, environment(root, ccwko))
    try:
        exercise.drive()
        exercise.require_shadow_rows(exercise.shadow_sites)
        exercise.readback()
    except StepFailed as failed:
        print(f"stopped at {failed}; see {out / 'run.log'}", file=sys.stderr)
        return 1
    finally:
        exercise.collect()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
