"""release_folder: take a ccwuji request folder off its partner zones, for codeteam_jj.release_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def release_folder(request_folder, *, config, run=None) -> str:
    """Run `ccwuji folder release <request_folder>` (actor codeteam-land) and return ccwuji's outcome: "released" when
    the folder was on its partners and now sits on its zone alone, "not-on-partners" when it was not on them.

    A ccwuji refusal raises JjError with ccwuji's answer on `answer` (codeteam_ccwuji). Under history "jj" it raises
    JjError before any process starts."""
    if host.history() != "ccwuji":
        raise host.JjError("release_folder: only under history \"ccwuji\"")
    return host.codeteam_ccwuji(["folder", "release", str(request_folder)], request_folder, config=config,
                                run=run)["outcome"]
