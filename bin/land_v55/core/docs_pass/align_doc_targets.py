# align_doc_targets: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def align_doc_targets(tree: Path, targets: dict, groups: set[tuple]) -> None:
    for group in groups:
        versions = {file: _version((tree / file).read_text()) for file in group if (tree / file).exists()}
        top = max([targets.get(file) or version for file, version in versions.items() if version] or [None], default=None)
        for file, version in versions.items():
            if version and top:
                targets[file] = top
