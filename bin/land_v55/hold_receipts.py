from __future__ import annotations

import base64

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def hold_receipts(team: Team, file_set: dict[str, bytes | None]) -> None:
    """Hold a G9 receipts file set outside the integration folder until the next G7 receipts commit takes it
    (SPEC-tatertot-stage5 §2 G9, "Where it waits"): merged into what is held already (held_receipts), the later set
    winning on a path in both, and written whole (save_record) to held_receipts_file, each content base64-encoded and
    a removal kept as null. The caller holds the landing lock, under which G7 reads the held set and the publish drops
    it once G7's receipts commit took it (drop_taken_receipts)."""
    held = {**host.held_receipts(team), **file_set}
    host.save_record(host.held_receipts_file(team),
                     {path: None if content is None else base64.b64encode(content).decode("ascii")
                      for path, content in held.items()})
