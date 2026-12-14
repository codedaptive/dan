"""owners_check: every tracked file has exactly one owner in the team manifest.

Usage: python3 scripts/owners_check.py [--manifest PATH] [--repo DIR]
Prints one line per problem and a summary; exits 0 when there are none, else 1.
"""
import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from dan.manifest import reader
from owner_problems import owner_problems  # noqa: E402  (needs lib/ on sys.path)


def main(argv: list[str] | None = None, files: list[str] | None = None) -> int:
    """Check the manifest's owners against `files`, or `git ls-files` of the repo when None."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args(argv)
    manifest = reader.loads((args.manifest or args.repo / "teams" / "codeteam-jj.toml").read_text())
    if files is None:
        files = subprocess.run(["git", "-C", str(args.repo), "ls-files"], capture_output=True,
                               text=True, check=True).stdout.splitlines()
    problems = owner_problems(manifest, files)
    for rel, owners in problems:
        print(f"OWNED-TWICE {rel} {','.join(owners)}" if owners else f"UNOWNED {rel}")
    unowned = sum(1 for _, owners in problems if not owners)
    print(f"owners_check: {len(files)} files, {unowned} unowned, {len(problems) - unowned} owned twice")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
