"""commit_of: the full commit ID a revision names, or "" when it names no single commit."""

from pathlib import Path
import subprocess

import codeteam_jj


def commit_of(repo, revision, *, config=None, run=None) -> str:
    """Return the full commit ID revision names in repo; "" means it names no single commit (unknown, ambiguous or
    divergent), or that the layer route's own call failed past the refusals below: under jj a `jj log` that fails for
    another reason (such as a revset jj cannot parse), under history "ccwuji" the layer's git call (not a repository;
    git missing too, except for a bare word, whose git-ref retry then raises FileNotFoundError).

    With a team's jj config, a jj-style revision (a change ID or prefix, one starting with "@", or one ending in jj's
    parent "-") goes through codeteam_jj.resolve_revision, which under history "ccwuji" reads git and ccwuji's squash
    refs and starts no jj. The layer's refusals raise JjError: a config that is not a file, a refused [land] history,
    and under jj a folder that is not a jj repository or a missing or too-old jj. A bare change-ID-shaped word the layer
    cannot resolve may still be a bookmark (such as `sky`), so it is tried once as a git ref. Without a config, a bare
    "@" is "": git reads it as HEAD, not jj's working copy. Everything else is one `git rev-parse`: it reads no jj
    config and never touches jj's operation log, which init relies on before the team's jj config exists."""
    if config is not None and _jj_style(revision):
        _require_layer(repo, config, run)
        try:
            return codeteam_jj.resolve_revision(repo, revision, config=config, run=run)[1]
        except codeteam_jj.JjError:
            # Only a bare word may be a bookmark; "@" and "<rev>-" stay jj's, since git would read "@" as HEAD, which
            # the layer deliberately refuses under ccwuji.
            if not codeteam_jj._CHANGE_ID.fullmatch(revision):
                return ""
    elif revision == "@":
        return ""
    found = (run or subprocess.run)([codeteam_jj.GIT, "rev-parse", "--verify", "-q", f"{revision}^{{commit}}"],
                                    cwd=str(repo), capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return found.stdout.strip() if found.returncode == 0 else ""


def _jj_style(revision) -> bool:
    # jj writes change IDs in k-z and git writes commit IDs in hex, so the two shapes never overlap.
    return revision.startswith("@") or revision.endswith("-") or bool(codeteam_jj._CHANGE_ID.fullmatch(revision))


def _require_layer(repo, config, run) -> None:
    # Raise the layer's refusals here, because resolve_revision raises them as the same JjError that means "no
    # single commit". resolve_revision checks jj's version again; that second `jj --version` is the price of telling
    # the two apart without changing the layer. Under ccwuji nothing starts jj and no .jj is kept, so neither the .jj
    # folder nor jj's version is asked (S-94).
    if not Path(config).is_file():
        raise codeteam_jj.JjError(f"no jj config at {config}")
    if codeteam_jj.history() == "jj":
        codeteam_jj._jj_dir(repo)
        codeteam_jj.require_version(repo, config=config, run=run)
