from __future__ import annotations

from dan.manifest.landing import land_v55
from dan.manifest.with_docs_seat import with_docs_seat
from dan.ports.session import RuntimePorts


def add_docs_seat(ports: RuntimePorts, t, new: bool) -> None:
    if not new or not land_v55(t) or any(a.get("agent") == "docs" for a in t.assistants.values()):
        return
    try:
        from dan.manifest.seats import seat_name
        name = seat_name(t.m, "docs")
    except (ImportError, ValueError):
        return
    text = ports.files.read_text(t.manifest)
    try:
        updated = with_docs_seat(text, name)
    except ValueError:
        return
    if updated == text:
        return
    ports.files.write_text(t.manifest, updated)
    t.assistants[name] = {"name": name, "agent": "docs", "tier": "design"}
