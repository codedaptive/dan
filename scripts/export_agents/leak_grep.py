"""leak_grep: the export's gate. Finds every private term in a bundle's paths and lines."""
import re


def leak_grep(files: dict[str, str], terms: list[tuple[str, re.Pattern]]) -> list[str]:
    """files: bundle-relative path -> text. Returns "<path>: <term>" for a path that matches and
    "<path>:<line>: <term>" for each line that matches, the term as written. An empty list is clean."""
    hits = []
    for path, text in files.items():
        hits += [f"{path}: {written}" for written, pattern in terms if pattern.search(path)]
        for number, line in enumerate(text.splitlines(), start=1):
            hits += [f"{path}:{number}: {written}" for written, pattern in terms if pattern.search(line)]
    return hits
