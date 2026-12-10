"""widen_for_run: add paths to a ccwuji folder's checkout for a test run, for codeteam_jj.widen_for_run."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def widen_for_run(folder, paths, *, run=None, wait=True) -> tuple:
    """Run `ccwuji folder widen <folder> <path>...` (actor codeteam-land) once per host._argv_batches(paths) batch, in
    order, and return the sparse paths the folder's checkout gained by them, in sparse_list's order; () when it gained
    none or already held ".", the whole tree. No paths make no widen call.

    The widening is for a run, not a need: it records nothing on the request (never `ccwuji need`), and narrow_folder
    takes it back. A ccwuji refusal of any batch raises JjError with ccwuji's answer on `answer` (codeteam_ccwuji),
    and no later batch runs. wait goes to each ccwuji call (`folder widen`): with wait True a refusal on a held Wuji
    lock is waited out (codeteam_ccwuji); with wait False it raises after one call."""
    before = set(host.sparse_list(folder, run=run))
    for batch in host._argv_batches(paths):
        host.codeteam_ccwuji(["folder", "widen", str(folder), *batch], folder, run=run, wait=wait)
    return tuple(path for path in host.sparse_list(folder, run=run)
                 if "." not in before and path not in before)
