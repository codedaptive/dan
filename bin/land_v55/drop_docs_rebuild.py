from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def drop_docs_rebuild(rec: dict, folder: Path, cfg: Path) -> None:
    """Put the integration folder's @ back on integration's content before a verdict moves the folder: restore each
    path the [land.docs] after step changed for G7 (rec["docs_rebuilt"], kept by rebuild_landed_docs). The folder's
    files are auto-tracked, so without this a publish, reset or docs stamp would leave the rebuilt files as a
    non-empty working-copy commit, a stray head. "all" (rebuild_landed_docs could not read which paths changed) runs a
    bare `jj restore`, which puts every path of @ back: after G6's land @ holds nothing else meant to be kept. Nothing
    to do when rec holds no such paths. A JjError propagates."""
    paths = rec.get("docs_rebuilt")
    if not paths:
        return
    if paths == "all":
        host.codeteam_jj._jj(["restore"], folder, cfg, None)
        return
    # root-file: names one exact path from the folder's root; json.dumps quotes it as a jj string literal.
    host.codeteam_jj._jj(["restore", "--", *(f"root-file:{host.json.dumps(path)}" for path in paths)], folder, cfg,
                         None)
