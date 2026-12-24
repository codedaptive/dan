"""The landing settings shared by patrol and the session library."""


def jin2(manifest) -> bool:
    land = manifest.get("land") or {}
    jin = land.get("jin")
    if type(jin) is int:
        return jin == 2
    roots = land.get("root_files")
    return isinstance(roots, (list, tuple)) and "jin.toml" in roots


def landing(t):
    """The team lands with codeteam-land (branch flow v5.4 or v5.5; `land_v55` tells them apart)."""
    return bool((t.m.get("land") or {}).get("enabled"))


def landing_branch(t) -> str:
    return (t.m.get("land") or {}).get("landing", "landing")


def land_v55(t) -> bool:
    """Branch flow v5.5 is on: `[land] v55 = true`, a TOML boolean only (as codeteam-land reads it)."""
    return uses_v55(t.m)


def uses_v55(manifest):
    return (manifest.get("land") or {}).get("v55") is True
