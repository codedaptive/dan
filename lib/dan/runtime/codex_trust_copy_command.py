import argparse

from dan.paths.manifest_stem import manifest_stem
from dan.runtime.codex_trust_copy import codex_trust_copy


def codex_trust_copy_command(session, args: argparse.Namespace) -> str | None:
    """Copy the team's approved hook trust; return the refusal, or None when done."""
    files = session.ports.files
    try:
        team = session.Team(args.manifest)
        codex_trust_copy(files, manifest_stem(str(team.manifest)), files.read_bytes(args.approval_profile),
                         environ=session.ports.env, install_path=args.install_path)
    except (OSError, ValueError) as error:
        return f"codex-trust-copy: {error}"
    return None
