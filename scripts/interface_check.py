"""interface_check: every item of each lane's interface document is still in the code.

Usage: python3 scripts/interface_check.py [--repo DIR] [--manifest PATH] [--teams-root DIR] [--launchd-dir DIR]
                                          [--docs DIR]
Prints `MISSING <lane> <section>: <item>` for each documented item the code no longer has, `MISSING-DOC <lane>
<path>` for a lane with no document, then a summary; exits 1 if it printed either, else 0. New items are not
reported: rerun scripts/interface_extract.py to add them.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from interface.cli_inputs import cli_inputs  # noqa: E402  (the package is found through the line above)
from interface.extract import extract  # noqa: E402
from interface.missing import missing  # noqa: E402


def main(argv: list[str] | None = None, files: list[str] | None = None) -> int:
    """Check the documents in --docs against `files`, or the repo's `git ls-files` when None."""
    args, manifest, files = cli_inputs(argv, __doc__, "--docs", files)
    lanes = extract(args.repo, manifest, files, args.teams_root, args.launchd_dir)
    gone = absent = 0
    for lane, sections in lanes.items():
        doc = args.docs / f"{lane}.md"
        if not doc.is_file():
            print(f"MISSING-DOC {lane} {doc}")
            absent += 1
            continue
        for line in missing(doc.read_text(), sections):
            print(f"MISSING {lane} {line}")
            gone += 1
    print(f"interface_check: {len(lanes)} lanes, {gone} missing items, {absent} missing documents")
    return 1 if gone or absent else 0


if __name__ == "__main__":
    raise SystemExit(main())
