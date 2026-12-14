from __future__ import annotations

host: object


def wuji_base(tree: Path | str) -> str | None:
    """Return the base from Wuji status or warn once and leave the recorded values unchanged."""
    try:
        base = host.codeteam_jj.codeteam_ccwuji(["status"], tree, actor=None).get("base")
    except host.codeteam_jj.JjError as error:
        reason = " ".join(str(error).split()) or "ccwuji status failed"
    else:
        if isinstance(base, str) and base.strip():
            return base.strip()
        reason = "ccwuji status returned no base"
    print(f"{tree}: base not recorded: {reason}", file=host.sys.stderr)
    return None
