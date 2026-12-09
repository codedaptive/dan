"""squash_wos: the work orders a squash's commits name, for its PUBLISHED_FILE row: under history ccwuji from the
Wuji-Request trailers (or Request: tokens) of the commits the squash was made from, otherwise from the Request lines of
the squash's jj evolog."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The punctuation that may follow a `Request: <wo>` token in prose, stripped from it.
_TRAILING = ".,;:)"


def squash_wos(folder: Path, commit: str, cfg: Path) -> list[str] | None:
    """The work orders commit's squash names, each once, sorted; [] when none names one. It runs after the publish,
    so it never raises: None with one stderr line when they cannot be read.

    Under history "ccwuji" commit is the squash S, read with git in folder: its source Z is its `Wuji-Squash-Of:`
    trailer, else (a merge) its second parent; S has neither: None. Each commit of S^1..Z gives the values of its
    `Wuji-Request: rwt-<wo>` lines without the rwt- prefix, or, with none, the token after each `Request:` in it.
    Otherwise the names are those of the `Request: <wo>` lines of every commit in commit's jj evolog."""
    try:
        if host.codeteam_jj.history() == "ccwuji":
            return _ccwuji_wos(folder, commit, cfg)
        return sorted({name for name in (line.removeprefix("Request:").strip() for line in host.codeteam_jj._jj(
            ["evolog", "-r", commit, "--no-graph", "-T", 'commit.description() ++ "\\n"'], folder, cfg, None
        ).stdout.splitlines() if line.startswith("Request:")) if name})
    except Exception as e:
        print(f"work orders of {commit[:12]} not read: {e}", file=host.sys.stderr)
        return None


def _ccwuji_wos(folder: Path, commit: str, cfg: Path) -> list[str]:
    """The names of the commits S^1..Z of the squash commit (see squash_wos); ValueError when S has no source."""
    parents, *message = host.codeteam_jj._git(["log", "-1", "--format=%P%n%B", commit], folder, cfg, None
                                              ).stdout.splitlines()
    parents = parents.split()
    source = next((line.removeprefix("Wuji-Squash-Of:").strip() for line in message
                   if line.startswith("Wuji-Squash-Of:")), None) or (parents[1] if len(parents) > 1 else None)
    if source is None:
        raise ValueError("it has no Wuji-Squash-Of trailer and is not a merge")
    log = host.codeteam_jj._git(["log", "--format=%B%x00", f"{parents[0]}..{source}"], folder, cfg, None).stdout
    return sorted({name for body in log.split("\x00") for name in _names(body) if name})


def _names(body: str) -> list[str]:
    """One commit message's names: its Wuji-Request values without rwt-, else its Request: tokens."""
    trailers = [line.removeprefix("Wuji-Request:").strip().removeprefix("rwt-") for line in body.splitlines()
                if line.startswith("Wuji-Request:")]
    return trailers or [token.rstrip(_TRAILING) for token in host.re.findall(r"Request:\s*(\S+)", body)]
