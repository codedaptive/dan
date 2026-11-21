# clone_shell_path: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def clone_shell_path(path: str) -> str:
    # Remote manifests use ~/...; quote the suffix without suppressing the remote home's expansion.
    return '"$HOME"/' + shlex.quote(path[2:]) if path.startswith("~/") else shlex.quote(path)
