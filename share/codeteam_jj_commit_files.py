"""commit_files: one commit of named paths in a zone folder, or in the integration folder inside a landing, for
codeteam_jj.commit_files."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def commit_files(folder, paths, message, *, config=None, run=None, wait=True) -> str:
    """Commit paths in folder with message through `ccwuji commit-files` (actor codeteam-land), and return the new
    commit's full ID from ccwuji's answer. folder is a zone folder at its zone's tip, or the integration folder inside a
    landing (SPEC-cli 06). A ccwuji refusal raises JjError with ccwuji's answer on `answer` (codeteam_ccwuji); wait is
    passed to codeteam_ccwuji, which with wait True waits out a refusal on a held Wuji lock."""
    return host.codeteam_ccwuji(["commit-files", *paths, f"--message={message}"], folder, config=config,
                                run=run, wait=wait)["commit"]
