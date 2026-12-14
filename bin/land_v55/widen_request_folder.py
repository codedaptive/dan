from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def widen_request_folder(team: Team, rec: dict) -> tuple[str, ...]:
    """Add to a v5.5 request folder the paths request_folder_target gives for the record that uncovered_paths still
    finds missing (a path the record already holds and the folder already checks out is skipped), and return those
    added: the sparse paths the folder holds after the widen that it did not before, in sparse_list's order. When none
    is missing, widen_folder is not called.
    Each try is refused at once when ccwuji's folders lock (`ccwuji need` takes it) is held, and after ccwuji's own
    ~10 s wait when its op-log lock is (widen_folder's wait=False); ccwuji_folder_retry then calls it again with no
    deadline, printing once whose lock it waits for. The sparse set is read before the first try, so a path a try
    added before it met the busy lock is still reported. When the target differs from the record's paths, the record
    takes it once the widen has returned (uncommitted reads rec["paths"]); a failed widen saves nothing."""
    target = host.request_folder_target(team, rec)
    lib = host.codeteam_jj
    before = set(lib.sparse_list(rec["tree"]))
    missing = lib.uncovered_paths(rec["tree"], target, before, rec["paths"], recorded_folders=False)
    if missing:
        host.ccwuji_folder_retry(lambda: lib.widen_folder(rec["tree"], missing, wait=False),
                                 f"folder-widen {rec['wo']}" if "wo" in rec else f"folder-widen {rec['tree']}")
    added = tuple(path for path in lib.sparse_list(rec["tree"]) if path not in before)
    if target != rec["paths"]:
        rec["paths"] = target
        team.save_wo(rec)
    return added
