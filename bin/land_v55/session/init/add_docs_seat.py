from __future__ import annotations

host: object


def add_docs_seat(t, new) -> None:
    """For a new [land] v55 team with no docs assistant, append one `[[assistants]]` entry whose agent is "docs",
    named by seat_name(manifest, "docs"), to the manifest and to t.assistants (SPEC v5.5 §26 step 2). Writes nothing
    when seat_name cannot be imported or refuses the manifest."""
    if not new or not host.land_v55(t) or any(a.get("agent") == "docs" for a in t.assistants.values()):
        return
    if str(host.TOOL_DIR / "share") not in host.sys.path:
        host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
    try:
        from codeteam_seat_name import seat_name
        name = seat_name(t.m, "docs")
    except (ImportError, ValueError):
        return
    with t.manifest.open("a") as f:
        f.write(f'\n[[assistants]]\nname = {host.json.dumps(name)}\nagent = "docs"\ntier = "design"\n')
    t.assistants[name] = {"name": name, "agent": "docs", "tier": "design"}
