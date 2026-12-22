"""Read supplied TOML. The caller owns file access, path expansion, caching and error policy."""
import tomllib
from tomllib import TOMLDecodeError
from typing import cast

from dan.manifest.landing import jin2
from dan.model.errors import JjError, ManifestDepthError, ManifestError, TextError
from dan.model.files import record_text
from dan.model.team import Team


def loads(source: str | bytes) -> Team:
    """Decode binary input as UTF-8. Preserve unknown keys and propagate decoding and syntax errors."""
    text = source.decode("utf-8") if isinstance(source, bytes) else source
    return cast(Team, tomllib.loads(text))


def uses_jin(team: Team, *, strict: bool = False) -> bool:
    """Only an explicit int [land] jin = 0 turns ccjin off; otherwise jin = 2 or jin.toml in the landing root files."""
    land = team.get("land") or {}
    if not (strict or isinstance(land, dict)):
        return False
    jin = land.get("jin")
    if type(jin) is int and jin == 0:
        return False
    roots = land.get("root_files")
    return jin2(team) or (isinstance(roots, (list, tuple)) and "jin.toml" in roots)


def runs_ccjin(team) -> bool:
    """Read root files through the landing team's settings or the session team's manifest."""
    if hasattr(team, "c"):
        jin = (team.m.get("land") or {}).get("jin")
        if type(jin) is int and jin == 0:
            return False
        return jin2(team.m) or "jin.toml" in (team.c("root_files", []) or [])
    return uses_jin(team.m, strict=True)


def landing_root(team: Team, stem: str) -> str:
    """Landing and the watchdog fall back to the manifest filename, including for an empty root."""
    return team.get("worktree_root") or f"~/devlop/team-{stem}"


def session_root(team: Team) -> str:
    """A session uses the product when the key is absent. An explicit empty root is significant."""
    return team["worktree_root"] if "worktree_root" in team else f"~/devlop/{team['product']}-team"


def manifest_data(source: bytes, *, binary: bool = False) -> Team:
    """Give file readers distinct model errors without deciding which failures a caller tolerates."""
    try:
        return loads(source if binary else record_text(source, "strict"))
    except UnicodeDecodeError as error:
        raise TextError(str(error)) from error
    except TOMLDecodeError as error:
        raise ManifestError(str(error)) from error
    except RecursionError as error:
        raise ManifestDepthError(str(error)) from error


def team_history(team: Team, path: str) -> str:
    """An omitted history selects Wuji. An invalid table or an unknown history is a refusal."""
    land = team.get("land", {})
    if not isinstance(land, dict):
        raise JjError(f"[land] = {land!r} in {path}: codeteam needs a table")
    value = land.get("history", "ccwuji")
    if value != "ccwuji":
        raise JjError(f"[land] history = {value!r} in {path}: codeteam knows only \"ccwuji\"")
    return value
