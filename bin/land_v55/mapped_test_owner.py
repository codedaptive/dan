from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def mapped_test_owner(team: Team, name: str) -> str | None:
    """The zone the team's test owner map gives the test name, or None.

    The map is the JSON file the manifest's test_owners names, relative to the repo: {"lanes": {"<zone>": ["<test
    name>", ...]}}. Unset or empty: None, and nothing is read. A zone's list matches when it holds name, or, for a
    dotted module name (is_module_name, with a "."), its last dot-separated part (tests.test_x matches "test_x"). Of
    the team's zones whose list matches, one is the owner, two or more give "orc", none gives None; zones the team
    does not have are ignored. A map that
    cannot be read, is not JSON or has the wrong shape gives None and one stderr line naming it, so the caller
    falls back to the test's path."""
    if not (value := team.c("test_owners", None)):
        return None
    try:
        lanes = _lanes(host.json.loads((team.repo / value).read_text()))
    except (OSError, TypeError, ValueError) as error:  # TypeError: a test_owners that is not a path string
        print(f"test_owners {value}: {error}; the owner is found by path", file=host.sys.stderr)
        return None
    forms = {name, name.rsplit(".", 1)[-1]} if "." in name and host.is_module_name(name) else {name}
    owners = [zone for zone in team.zones if not forms.isdisjoint(lanes.get(zone, []))]
    if len(owners) > 1:
        return "orc"
    return owners[0] if owners else None


def _lanes(data: object) -> dict[str, list[str]]:
    """The map's lanes, checked: an object of zone to a list of test names; ValueError otherwise."""
    lanes = data.get("lanes") if isinstance(data, dict) else None
    if not isinstance(lanes, dict):
        raise ValueError('not an object with a "lanes" object')
    for zone, tests in lanes.items():
        if not isinstance(tests, list) or not all(isinstance(test, str) for test in tests):
            raise ValueError(f'lane "{zone}" is not a list of test names')
    return lanes
