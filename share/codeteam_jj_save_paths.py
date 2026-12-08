"""save_paths: save named paths of a ccwuji request folder as one commit, for codeteam_jj.save_paths."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def save_paths(folder, paths, sentence, *, config, run=None) -> tuple:
    """Run `ccwuji save <sentence> --path <path>...` in folder and return ((path, change), ...) from ccwuji's "saved"
    list, or () when ccwuji answers "unchanged". paths are plain paths, never revsets. save is the request's own verb,
    so it carries no --actor.

    A ccwuji refusal raises JjError with ccwuji's answer on `answer` (its refused_paths among it; codeteam_ccwuji).
    Under history "jj" it raises JjError before any process starts."""
    if host.history() != "ccwuji":
        raise host.JjError("save_paths: only under history \"ccwuji\"")
    answer = host.codeteam_ccwuji(["save", sentence, *(item for path in paths for item in ("--path", path))], folder,
                                  config=config, actor=None, run=run)
    if answer["outcome"] == "unchanged":
        return ()
    return tuple((saved["path"], saved["change"]) for saved in answer["saved"])
