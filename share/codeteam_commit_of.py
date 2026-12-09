"""commit_of: the full commit ID a revision names, or "" when it names no single commit."""

from pathlib import Path
import subprocess

import codeteam_jj


def commit_of(repo, revision, *, config=None, run=None) -> str:
    """Return the full commit ID revision names in repo; "" means it names no single commit (unknown or ambiguous),
    or that the layer route's own git call failed past the refusals below (not a repository; git missing too, except
    for a bare word, whose git-ref retry then raises FileNotFoundError).

    With a team's jj config, a layer-style revision (a change ID or prefix, one starting with "@", or one ending in
    the parent "-") goes through codeteam_jj.resolve_revision, which reads git and ccwuji's squash refs. The layer's
    refusals raise JjError: a config that is not a file, and a refused [land] history. A bare change-ID-shaped word
    the layer cannot resolve may still be a bookmark (such as `sky`), so it is tried once as a git ref. Without a
    config, a bare "@" is "": git reads it as HEAD, not the working copy. Everything else is one `git rev-parse`: it
    reads no config, which init relies on before the team's jj config exists."""
    if config is not None and _jj_style(revision):
        _require_layer(config)
        try:
            return codeteam_jj.resolve_revision(repo, revision, config=config, run=run)[1]
        except codeteam_jj.JjError:
            # Only a bare word may be a bookmark; "@" and "<rev>-" stay the layer's, since git would read "@" as HEAD,
            # which the layer deliberately refuses.
            if not codeteam_jj._CHANGE_ID.fullmatch(revision):
                return ""
    elif revision == "@":
        return ""
    found = (run or subprocess.run)([codeteam_jj.GIT, "rev-parse", "--verify", "-q", f"{revision}^{{commit}}"],
                                    cwd=str(repo), capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return found.stdout.strip() if found.returncode == 0 else ""


def _jj_style(revision) -> bool:
    # Change IDs are written in k-z and git writes commit IDs in hex, so the two shapes never overlap.
    return revision.startswith("@") or revision.endswith("-") or bool(codeteam_jj._CHANGE_ID.fullmatch(revision))


def _require_layer(config) -> None:
    # Raise the layer's refusals here, because resolve_revision raises them as the same JjError that means "no
    # single commit": a config that is not a file, and a refused [land] history.
    if not Path(config).is_file():
        raise codeteam_jj.JjError(f"no config file at {config}")
    codeteam_jj.history()
