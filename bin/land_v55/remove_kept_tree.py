from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def remove_kept_tree(team: Team, rec: dict, cfg: Path) -> None:
    """Delete the request folder rec["tree"] that jj no longer knows. `jj workspace forget` on a kept folder (jj
    0.47.1) drops its git link, so neither jj nor git can remove it, and remove_request_tree calls this to delete it.
    It deletes only when the folder is not a symlink, lies inside the team's wo/ folder (not wo/ itself), is a jj
    workspace of team.repo (its .jj/repo names team.repo's .jj/repo), and jj's workspace list does not name
    rec["workspace"]; otherwise it dies naming the guard that failed and deletes nothing. A failing workspace list
    dies too."""
    tree = host.Path(rec["tree"])
    wo_root = (team.root / "wo").resolve()
    if tree.is_symlink():
        host.die(f"{rec['wo']}: {tree} is a symlink; not removed")
    if wo_root not in tree.resolve().parents:
        host.die(f"{rec['wo']}: {tree} is not inside {wo_root}; not removed")
    pointer = tree / ".jj" / "repo"
    expected = (host.Path(team.repo) / ".jj" / "repo").resolve()
    if not pointer.is_file() or (tree / ".jj" / pointer.read_text().strip()).resolve() != expected:
        host.die(f"{rec['wo']}: {tree} is not a jj workspace of {team.repo}; not removed")
    try:
        listed = host.codeteam_jj._jj(["--ignore-working-copy", "workspace", "list"], team.repo, cfg, None).stdout
    except host.codeteam_jj.JjError as e:
        host.die(f"{rec['wo']}: cannot list jj workspaces to check {tree}: {e}", 1)
    if rec["workspace"] in {line.split(":", 1)[0] for line in listed.splitlines()}:
        host.die(f"{rec['wo']}: jj still lists workspace {rec['workspace']}; {tree} not removed")
    host.shutil.rmtree(tree)
