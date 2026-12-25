from collections.abc import Mapping


def integration_branch(m: Mapping) -> str:
    return (m.get("land") or {}).get("integration") or (
        m.get("base", "main") if m.get("mode") == "lab" else m.get("integration", "integration")
    )
