host: object  # set by bin/codeteam-continue before this file runs: its globals, read at call time


def teams():
    """product -> team folder, for every manifest."""
    import tomllib
    out = {}
    for m in (host.HOME / "teams").glob("*.toml"):
        try:
            d = tomllib.loads(m.read_text())
        except Exception:
            continue
        root = host.Path(host.os.path.expanduser(d.get("worktree_root") or f"~/devlop/team-{d.get('product', m.stem)}"))
        out[d.get("product", m.stem)] = root / "team"
    return out
