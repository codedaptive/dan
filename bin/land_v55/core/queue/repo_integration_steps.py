# repo_integration_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def repo_integration_steps(tree: str | Path, folder: str, cls: str, zone_tool: str, files: list[str] | None = None,
                           docs: tuple[str, ...] = (".md",)) -> list[tuple[str, str]]:
    if files is None:
        return repo_test_steps(tree, folder, "integration", cls, zone_tool)
    return repo_test_steps(tree, folder, "integration", cls, zone_tool, files=files, docs=docs)
