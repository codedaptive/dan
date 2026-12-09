"""cmd_backfill_wos: fills in the wos of the PUBLISHED_FILE rows published from a time on that lack it, under history
ccwuji, where those rows were written without it."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_backfill_wos(team: Team, a: object) -> None:
    """Give each PUBLISHED_FILE row whose time is at or after a.since (ISO 8601, naive is local time) and that has no
    wos key the work orders of its squash (squash_wos), and print `<line number> <zone> <change_id> <wos as JSON>` for
    each row filled. The squash S is the row's landed commit when its message has `Wuji-Change-Id: <change_id>`, else
    the first of landed's later parents (not the first) whose message has it; a row whose S is not found or whose wos cannot
    be read stays as it is, with one stderr line naming its line number.

    With a.dry_run nothing is written: the lines, then `dry run: nothing written`. Otherwise, under the landing lock and
    refused while a landing waits (LANDING_FILE), the record is replaced at once by a temp file in team.dir in which
    each filled row is that row with "wos" right after "landed" and every other line is byte-identical; then the lines
    and `filled <n> rows of <file>`. Refused off history ccwuji and for a --since that does not parse."""
    if host.codeteam_jj.history() != "ccwuji":
        host.die("backfill-wos: the team's history is not ccwuji; its publishes record wos already")
    since = _time(a.since)
    if since is None:
        host.die(f"backfill-wos: --since {a.since!r} is not an ISO 8601 time")
    path = team.dir / host.PUBLISHED_FILE
    if a.dry_run:
        _print(_filled(team, path, since)[1])
        print("dry run: nothing written")
        return
    with host.Lock(team):
        if (team.dir / host.LANDING_FILE).exists():
            host.die(f"backfill-wos: a landing waits for its verdict ({host.LANDING_FILE}); run it again once it ends")
        lines, filled = _filled(team, path, since)
        if filled:
            temp = team.dir / f".{host.PUBLISHED_FILE}.backfill"
            temp.write_text("".join(lines))
            host.os.replace(temp, path)
    _print(filled)
    print(f"filled {len(filled)} rows of {host.PUBLISHED_FILE}")


def _filled(team: Team, path: Path, since: dt.datetime) -> tuple[list[str], list[tuple[int, dict]]]:
    """The record's lines with the rows due filled in, and (line number, filled row) for each row filled."""
    cfg = host.jj_config(team)
    lines = path.read_text().splitlines(keepends=True) if path.is_file() else []
    filled = []
    for number, line in enumerate(lines, 1):
        row = host.json.loads(line) if line.strip() else {}
        if "wos" in row or (t := _time(row.get("time"))) is None or t < since:
            continue
        squash = _squash(team.repo, row, cfg)
        wos = None if squash is None else host.squash_wos(team.repo, squash, cfg)
        if wos is None:
            print(f"backfill-wos: line {number} ({row.get('change_id')}): its squash's work orders were not found",
                  file=host.sys.stderr)
            continue
        row = _with_wos(row, wos)
        lines[number - 1] = host.json.dumps(row) + "\n"
        filled.append((number, row))
    return lines, filled


def _squash(repo: Path, row: dict, cfg: Path) -> str | None:
    """The squash of the row: landed, or the first of landed's later parents, whose message has the row's
    Wuji-Change-Id line; None when none has it, the row has no landed, or git cannot read them."""
    mark = f"Wuji-Change-Id: {row.get('change_id')}"
    try:
        parents, message = _header(repo, row["landed"], cfg)
        if mark in message:
            return row["landed"]
        return next((parent for parent in parents[1:] if mark in _header(repo, parent, cfg)[1]), None)
    except Exception:
        return None


def _with_wos(row: dict, wos: list[str]) -> dict:
    """row with "wos" right after "landed", so the rest keep their order."""
    out = {}
    for key, value in row.items():
        out[key] = value
        if key == "landed":
            out["wos"] = wos
    return out


def _header(repo: Path, rev: str, cfg: Path) -> tuple[list[str], list[str]]:
    """rev's parents and the lines of its message, each line stripped."""
    first, *message = host.codeteam_jj._git(["log", "-1", "--format=%P%n%B", rev], repo, cfg, None).stdout.splitlines()
    return first.split(), [line.strip() for line in message]


def _print(filled: list[tuple[int, dict]]) -> None:
    for number, row in filled:
        print(f"{number} {row['zone']} {row['change_id']} {host.json.dumps(row['wos'])}")


def _time(value: object) -> dt.datetime | None:
    """value as an aware datetime, a naive one taken as local time; None when it is not an ISO 8601 str."""
    try:
        return host.dt.datetime.fromisoformat(value).astimezone()
    except (TypeError, ValueError):
        return None
