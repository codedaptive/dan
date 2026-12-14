"""interface_extract: write each lane's interface document, docs/interfaces/<lane>.md, from the tracked files.

Usage: python3 scripts/interface_extract.py [--repo DIR] [--manifest PATH] [--teams-root DIR] [--launchd-dir DIR]
                                            [--out DIR]
The sections, and what each reader can and cannot see, are in the modules of scripts/interface/. The documents
are generated: rerun this, never edit them; scripts/interface_check.py says what the code no longer has.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))

from interface.cli_inputs import cli_inputs  # noqa: E402  (the package is found through the line above)
from interface.extract import extract  # noqa: E402
from interface.render import render  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Write one <lane>.md per manifest lane into --out; print where."""
    args, manifest, files = cli_inputs(argv, __doc__, "--out")
    args.docs.mkdir(parents=True, exist_ok=True)
    lanes = extract(args.repo, manifest, files, args.teams_root, args.launchd_dir)
    for lane, sections in lanes.items():
        (args.docs / f"{lane}.md").write_text(render(lane, sections))
    print(f"interface_extract: {len(lanes)} lane documents written to {args.docs}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
