from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def make_designer_home(t) -> None:
    """Make the home folder of each external designer that has none (new-team.md step 10: a designer from day one).
    A designer's seat starts in its home; other external assistants keep init's warning, since their homes are made
    by whoever runs them."""
    for n, a in t.assistants.items():
        if a.get("role") != "designer" or t.managed(n):
            continue
        home = t.assistant_home(n)
        if not home.exists():
            home.mkdir(parents=True)
            host.say_line(f"assistant {n}: made its home {home}")
