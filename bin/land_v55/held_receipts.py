from __future__ import annotations

import base64

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def held_receipts(team: Team) -> dict[str, bytes | None]:
    """The receipts file set G9 holds for the next G7 receipts commit (held_receipts_file): {path: content, or None
    for a removed file}; {} when none is held. The file keeps each content base64-encoded, so any bytes survive JSON."""
    path = host.held_receipts_file(team)
    if not path.is_file():
        return {}
    return {name: None if content is None else base64.b64decode(content)
            for name, content in host.json.loads(path.read_text()).items()}
