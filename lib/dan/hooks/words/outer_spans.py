from collections.abc import Iterator

from dan.hooks.words.substitution_scan import SubstitutionScan


def outer_spans(steps: list[tuple[int, int]], scan: SubstitutionScan) -> Iterator[tuple[int, int]]:
    """The start and end in `scan`'s line of each expansion holding a substitution, found from the `steps` of an
    earlier reading of it; an expansion inside double quotes is one of its own."""
    for offset, _ in steps:
        scan.i = offset
        if scan.cmd[offset] != '"':
            if scan.expansion(False):
                yield offset, scan.i
            continue
        scan.i += 1
        while scan.cmd[scan.i:scan.i + 1] not in ("", '"'):
            start = scan.i
            got = scan.expansion(True)
            if got:
                yield start, scan.i
            scan.i += got is None
