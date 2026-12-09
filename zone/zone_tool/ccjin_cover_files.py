"""ccjin_cover_files: the paths of a file list that a ccjin check's covers take in, matched in Python by jin's rule."""
import re


def ccjin_cover_files(paths: list[str], covers: list[str]) -> list[str]:
    """Keep, in paths' order, each path some cover takes in, by jin's rule for `covers` (SPEC-jin, "Rules for the
    file"). A cover holding "*" or "?" is a glob: "*" matches any run of characters but "/", "?" one character but
    "/", every other character (including "[") is literal, and a glob covers each path it matches and everything
    under it. Any other cover (stripped, one trailing "/" dropped) covers the path equal to it and everything under
    it. Covers are repository-relative; jin refuses "**", so it gets no case here."""
    covers = [cover.strip().removesuffix("/") for cover in covers]
    return [path for path in paths if any(_matches(path, cover) for cover in covers)]


def _matches(path: str, cover: str) -> bool:
    if "*" in cover or "?" in cover:
        # Neither wildcard crosses "/", so a glob of k segments can only match the path's first k segments.
        parts = path.split("/")
        return _glob(cover).fullmatch("/".join(parts[:cover.count("/") + 1])) is not None
    return path == cover or path.startswith(cover + "/")


def _glob(cover: str) -> re.Pattern:
    wildcard = {"*": "[^/]*", "?": "[^/]"}
    return re.compile("".join(wildcard.get(piece) or re.escape(piece) for piece in re.split(r"([*?])", cover)))
