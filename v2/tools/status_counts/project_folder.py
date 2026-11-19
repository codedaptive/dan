"""The ~/.claude/projects folder name Claude Code gives a working directory."""


def project_folder(path: str) -> str:
    return path.replace("/", "-").replace(".", "-")
