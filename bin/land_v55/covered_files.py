from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def covered_files(covers: list[str], files: list[str]) -> list[str]:
    """The files, in files' order and once each, that one of a ccjin check's covers covers. Covers are as ccjin's
    JSON gives them: repo-relative, a trailing "/" ignored. "package" covers every file; "<dir>/package" every file
    under <dir> and every top-level file (no "/"), not the packages <dir> depends on by path; a cover with a
    wildcard (* ? [) a file it matches or a file under a folder it matches, part by part by owned_glob_matches' rule
    (`*` never crosses a "/"); any other cover the file
    equal to it and every file under it."""
    covered: set[str] = set()
    for cover in (entry.rstrip("/") for entry in covers):
        covered.update(_covered_by(cover, files))
    return [path for path in dict.fromkeys(files) if path in covered]


def _covered_by(cover: str, files: list[str]) -> list[str]:
    if cover == "package":
        return files
    if cover.endswith("/package"):
        under = cover.removesuffix("package")
        return [path for path in files if path.startswith(under) or "/" not in path]
    if any(ch in cover for ch in "*?["):
        # Each file's leading parts at the cover's depth: the file itself, or the folder of it the glob may match.
        depth = cover.count("/") + 1
        prefixes = {path: "/".join(path.split("/")[:depth]) for path in files if path.count("/") + 1 >= depth}
        matched = set(host.owned_glob_matches([cover], list(dict.fromkeys(prefixes.values()))))
        return [path for path, prefix in prefixes.items() if prefix in matched]
    return [path for path in files if path == cover or path.startswith(f"{cover}/")]
