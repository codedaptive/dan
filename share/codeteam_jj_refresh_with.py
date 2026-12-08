"""refresh_with: put a ccwuji zone folder on the merge of its zone with partner zones, or back on its zone alone, for
codeteam_jj.refresh_with."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def refresh_with(zone_folder, partners=(), *, config, run=None) -> tuple:
    """Run `ccwuji folder refresh <zone_folder>` with `--with <zone>` per partner, in order (actor codeteam-land), and
    return (merge, ((zone, tip), ...)): the merge commit the folder now sits on and each partner zone's tip in it, as
    ccwuji answers them. With no partners the folder goes back to its zone alone and the result is (None, ()).

    Takes no codeteam lock: the caller holds the zone's ZIT lock around it. A ccwuji refusal raises JjError with
    ccwuji's answer on `answer` (codeteam_ccwuji). Under history "jj" it raises JjError before any process starts."""
    if host.history() != "ccwuji":
        raise host.JjError("refresh_with: only under history \"ccwuji\"")
    answer = host.codeteam_ccwuji(
        ["folder", "refresh", str(zone_folder), *(item for zone in partners for item in ("--with", zone))],
        zone_folder, config=config, run=run)
    return answer.get("merge"), tuple((partner["zone"], partner["tip"]) for partner in answer.get("partners", ()))
