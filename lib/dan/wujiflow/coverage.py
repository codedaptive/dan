"""Temporary and persistent sparse coverage and request edits."""
from pathlib import Path

from dan.model.errors import JjError
from dan.model.release_result import ReleaseResult
from dan.paths import sparse
from dan.paths.argv import argv_batches
from dan.paths.wuji_record import wuji_record


def widen_folder(self, folder, paths, *, wait=True) -> tuple[str, ...]:
    """Widen a ccwuji folder, never removing a path; the folder's checked-out branch decides how.

    On zone/<z> it runs `ccwuji folder refresh`, which sets the zone paths of ccwuji's config and brings the folder to
    the zone's tip; paths are not used and the return is the sparse paths the folder holds after that it did not
    before, in sparse_list's order. On req/<z>/<name> uncovered_paths(folder, paths, sparse paths, the paths the
    request's record holds) are added with one `ccwuji need <path>...` per dan.paths.argv batch, in order, so the
    widen lasts, and those are returned: a path the record already holds (itself or a folder over it) and the cone already checks out needs nothing. On zone/ a folder whose
    sparse set held ".", the whole tree, returns (), and on req/ such a folder runs no `ccwuji need` and returns ().
    On any other branch, or none, JjError names the folder and nothing runs after the branch read. wait goes to each
    ccwuji call (`folder refresh`, each `need`): with wait True a refusal on a held Wuji lock is waited out
    (Wuji); with wait False it raises after one call. A widen for one run uses widen_for_run, which records
    no need."""
    branch = self.git.current_branch(folder)
    if branch.startswith("zone/"):
        before = set(self.git.sparse_paths(folder))
        self.wuji.refresh(folder, wait=wait)
        return tuple(path for path in self.git.sparse_paths(folder)
                     if "." not in before and path not in before)
    if not branch.startswith("req/"):
        raise JjError(f"widen_folder: {folder} is on {branch or 'no branch'}, neither a zone nor a request "
                           "folder")
    have = set(self.git.sparse_paths(folder))
    missing = tuple(self.uncovered_paths(folder, paths, have, _recorded_paths(self, folder)))
    for batch in argv_batches(missing):
        self.wuji.need(folder, tuple(batch), wait=wait)
    return missing


def _recorded_paths(self, folder) -> list[str]:
    found = wuji_record(self.files, folder)
    if found is None:
        return []
    return [*(found.record.get("work_order_paths") or []), *(found.record.get("needed_paths") or [])]


def uncovered_paths(self, tree, paths, have, recorded, *, recorded_folders=True) -> list[str]:
    """Wuji records folder cuts. Landing passes recorded_folders=False for its exact work order paths."""
    candidates = sparse.normalized_paths(paths)
    known = set(sparse.normalized_paths(recorded))
    root_files = {path for path in candidates if "/" not in path and path in known and path not in have
                  and "." not in have and self.is_file(Path(tree) / path)}
    return sparse.uncovered_paths(candidates, have, known, root_files, recorded_folders=recorded_folders)


def widen_for_run(self, folder, paths, *, wait=True) -> tuple:
    """Run `ccwuji folder widen <folder> <path>...` (actor codeteam-land) once per dan.paths.argv batch, in
    order, and return the sparse paths the folder's checkout gained by them, in sparse_list's order; () when it gained
    none or already held ".", the whole tree. No paths make no widen call.

    The widening is for a run, not a need: it records nothing on the request (never `ccwuji need`), and narrow_folder
    takes it back. A ccwuji refusal of any batch raises JjError with ccwuji's answer on `answer` (Wuji),
    and no later batch runs. wait goes to each ccwuji call (`folder widen`): with wait True a refusal on a held Wuji
    lock is waited out (Wuji); with wait False it raises after one call."""
    def widen(batch):
        return self.wuji.widen(folder, batch, wait=wait)

    return sparse.widen_for_run(paths, sparse_paths=lambda: self.git.sparse_paths(folder), widen=widen)


def refresh_with(self, zone_folder, partners=(), *, wait=True) -> tuple:
    """Run `ccwuji folder refresh <zone_folder>` with `--with <zone>` per partner, in order (actor codeteam-land), and
    return (merge, ((zone, tip), ...)): the merge commit the folder now sits on and each partner zone's tip in it, as
    ccwuji answers them. With no partners the folder goes back to its zone alone and the result is (None, ()).

    Takes no codeteam lock: the caller holds the zone's ZIT lock around it. A ccwuji refusal raises JjError with
    ccwuji's answer on `answer` (Wuji); wait is passed to Wuji, which with wait True waits out a
    refusal on a held Wuji lock."""
    answer = self.wuji.refresh(zone_folder, tuple(partners), wait=wait)
    return answer.get("merge"), tuple((partner["zone"], partner["tip"]) for partner in answer.get("partners", ()))


def release_folder(self, request_folder) -> ReleaseResult:
    answer = self.wuji.release(request_folder)
    return ReleaseResult(answer["outcome"], answer.get("base"), answer.get("from"), answer.get("to"))


def narrow_folder(self, folder, *, wait=True) -> tuple:
    """Run `ccwuji folder narrow <folder>` (actor codeteam-land), setting the folder's checkout back to the paths its
    record asks for (this drops what widen_for_run added), and return the checkout after it as ccwuji answers it in
    `paths`.

    A ccwuji refusal raises JjError with ccwuji's answer on `answer` (Wuji). wait goes to its ccwuji call
    (`folder narrow`): with wait True a refusal on a held Wuji lock is waited out (Wuji); with wait False
    it raises after one call."""
    return tuple(self.wuji.narrow(folder, wait=wait)["paths"])


def save_paths(self, folder, paths, sentence) -> tuple:
    """Run `ccwuji save <sentence> --path <path>...` in folder and return ((path, change), ...) from ccwuji's "saved"
    list, or () when ccwuji answers "unchanged". paths are plain paths, never revsets. save is the request's own verb,
    so it carries no --actor.

    A ccwuji refusal raises JjError with ccwuji's answer on `answer` (its refused_paths among it; Wuji)."""
    answer = self.wuji.save(folder, tuple(paths), sentence)
    if answer["outcome"] == "unchanged":
        return ()
    return tuple((saved["path"], saved["change"]) for saved in answer["saved"])


def commit_files(self, folder, paths, message, *, wait=True) -> str:
    """Commit paths in folder with message through `ccwuji commit-files` (actor codeteam-land), and return the new
    commit's full ID from ccwuji's answer. folder is a zone folder at its zone's tip, or the integration folder inside a
    landing (SPEC-cli 06). A ccwuji refusal raises JjError with ccwuji's answer on `answer` (Wuji); wait is
    passed to Wuji, which with wait True waits out a refusal on a held Wuji lock."""
    return self.wuji.commit_files(folder, tuple(paths), message, wait=wait)["commit"]
