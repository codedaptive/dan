host: object  # set by bin/codeteam-continue before this file runs: its globals, read at call time

from types import SimpleNamespace


def owner_refused(h, product: str, name: str) -> str | None:
    """The strict identity check before "continue" is typed into agent `name` of the team whose product is `product`
    (SPEC-gortex-additions-2026-11-28, section 3): None when herdr's pid and birth token for the session equal the
    identity its team's state recorded, else "unknown owner: <pid>" ("?" when herdr reports none) and nothing may
    be typed. A session with no recorded identity is refused. No team or no session for the name:
    "unknown owner: ?", with no identity read. main.py stores the returned text as the entry's `unknown_owner`.
    A manifest that does not load is skipped: this runs from cron, and one bad manifest must not stop the sweep."""
    for manifest in sorted((host.HOME / "teams").glob("*.toml")):
        try:
            t = host.Team(str(manifest))
        except (SystemExit, Exception):
            continue
        if t.product != product:
            continue
        s = t.session(name)
        if s is None:
            break
        rec = t.load_state().get(s.key, {})
        return host.identity_refused(SimpleNamespace(herdr=h, log=host.log), s, dict(rec), "continue")
    host.log(f"continue {name}: unknown owner: ?; no team session for this agent, so nothing sent")
    return "unknown owner: ?"
