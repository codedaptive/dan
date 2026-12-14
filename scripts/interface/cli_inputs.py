"""The arguments interface_extract and interface_check share, with the manifest and file list they name."""
import argparse
import subprocess
from dan.manifest import reader
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent


def cli_inputs(argv: list[str] | None, description: str, docs_option: str,
               files: list[str] | None = None) -> tuple[argparse.Namespace, dict, list[str]]:
    """(args, parsed manifest, tracked files): files when given, else the repo's `git ls-files`. docs_option is
    the flag naming the docs folder (--out to write it, --docs to read it), default <repo>/docs/interfaces."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--repo", type=Path, default=SCRIPTS.parent)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--teams-root", type=Path, default=Path.home() / "devlop")
    parser.add_argument("--launchd-dir", type=Path, default=Path.home() / "Library" / "LaunchAgents")
    parser.add_argument(docs_option, dest="docs", type=Path)
    args = parser.parse_args(argv)
    args.docs = args.docs or args.repo / "docs" / "interfaces"
    manifest = reader.loads((args.manifest or args.repo / "teams" / "codeteam-jj.toml").read_text())
    if files is None:
        files = subprocess.run(["git", "-C", str(args.repo), "ls-files"], capture_output=True,
                               text=True, check=True).stdout.splitlines()
    return args, manifest, files
