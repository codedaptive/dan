"""folders_on_work: the folders whose working copies sit on a zone's work, which a first squash leaves in place."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def folders_on_work(folder: Path, origin: str, key: str, cfg: Path) -> tuple[str, ...]:
    """The workspace names, in jj's order and each once, of the folders other than the zone folder whose working
    copies sit on the zone's work (roots(origin..key)::): request folders, whose join later moves them onto the
    squash, and any other workspace, such as a partner zone's folder left on a G4 merge, which never joins. The
    squash (codeteam_jj.squash) builds from copies and keeps the commits under every working copy, but names none of
    them, so they are read here. Under history "ccwuji", none: ccwuji's squash leaves the zone where it is and rewrites
    no commit a folder sits on."""
    if host.codeteam_jj.history() == "ccwuji":
        return ()
    names = host.codeteam_jj._log(folder, f"roots({origin}..{key}):: & working_copies() ~ @",
                                  host.codeteam_jj._FOLDER_NAMES, cfg, None)
    return tuple(dict.fromkeys(filter(None, map(str.strip, names.splitlines()))))
