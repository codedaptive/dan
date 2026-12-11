"""jj_git_noise: whether a path git reports in a colocated jj workspace is one jj never sees, for zone-tool's clean
check (which puts share/ on sys.path)."""


def jj_git_noise(path: str, sparse: tuple[str, ...], untracked: bool) -> bool:
    """True when jj's working copy never sees this git path, so it cannot make the workspace unclean.

    A sparse jj workspace leaves the files outside its sparse paths off disk, and git, reading the same folder,
    reports each of them deleted: a path no sparse path covers is noise. A sparse path covers a path when it is ".",
    equals it, or is a folder above it. An untracked path under cargo-target/ at the worktree root is noise too:
    in a CODETEAM_CARGO_TARGET=1 team it is codeteam-slot's default CARGO_TARGET_DIR (an explicit CARGO_TARGET_DIR
    overrides it), so it holds build output, never part of the change. A tracked file there is real content and is
    judged like any other."""
    if untracked and path.split("/", 1)[0] == "cargo-target":
        return True
    return not any(s == "." or path == s or path.startswith(s + "/") for s in sparse)
