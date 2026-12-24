import itertools

from dan.hooks.words.substitution_scan import SubstitutionScan
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.segments import segments


class _Holders(list[int | None]):
    def pairs(self, stdins, fallback):
        folders = dict.fromkeys(folder for folder, _ in fallback)
        for index in itertools.chain(self, itertools.repeat(None)):
            if index is None or index >= len(stdins) or not stdins[index]:
                yield fallback
            else:
                yield itertools.product(folders, stdins[index])


def _locations(scan, cmd):
    markers = {}
    parts = []
    start = 0
    for offset, _ in scan.steps:
        if scan.cmd[offset] not in '$`"':
            continue
        marker = chr(0xE000 + len(markers))
        if marker > '\uf8ff':
            return {}
        markers[marker] = offset
        parts.extend((scan.cmd[start:offset], marker))
        start = offset
    if not markers or markers.keys() & set(cmd):
        return {}
    parts.append(scan.cmd[start:])
    marked = tokens(''.join(parts))
    remove = str.maketrans('', '', ''.join(markers))
    original = tokens(cmd)
    if [word.translate(remove) for word in marked] != original:
        return {}
    groups = segments(marked)
    if [[word.translate(remove) for word in group] for group in groups] != segments(original):
        return {}
    return _unique_locations(groups, markers)


def _unique_locations(groups, markers):
    locations = {}
    for i, group in enumerate(groups):
        for char in ''.join(group):
            if char in markers:
                offset = markers[char]
                locations[offset] = None if offset in locations else i
    return locations


def held_substitutions(cmd: str) -> _Holders:
    scan = SubstitutionScan(cmd)
    try:
        scan.code(nested=False)
        locations = _locations(scan, cmd)
    except (ValueError, RecursionError):
        locations = {}
    return _Holders(locations.get(offset) for offset, count in scan.steps for _ in range(count))
