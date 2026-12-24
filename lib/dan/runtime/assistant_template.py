from __future__ import annotations

import sys
from pathlib import Path

from dan.ports.session import RuntimePorts
from dan.runtime.assistant_stem import assistant_stem
from dan.runtime.is_director import is_director
from dan.runtime.roles_landing import land_template


def assistant_template(ports: RuntimePorts, roles_dir: Path, t, name: str, row: dict) -> Path:
    if row.get("agent") == "docs":
        return roles_dir / "docs.md"
    director = roles_dir / "assistants" / "director.md"
    if is_director(row) and not ports.files.exists(director):
        sys.exit(f"assistant '{name}': no role template {director}")
    stem = assistant_stem(ports.files, roles_dir, name, row)
    tpl = land_template(ports, t, roles_dir / "assistants", stem) or roles_dir / "assistants" / f"{stem}.md"
    return tpl if ports.files.exists(tpl) else roles_dir / "assistant.md"
