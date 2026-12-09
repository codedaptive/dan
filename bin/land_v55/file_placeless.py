"""file_placeless: file every G7 failure owed where a failed filing must not stop the caller (SPEC v5.5 §11, "A
failure that names no place, beside a send-back")."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def file_placeless(team: Team, rec: dict, failures: Iterable[str] = ()) -> None:
    """Owe rec's "g7_placeless" and failures (off_path_fix_forward with owe_only): an owe that raises propagates, as
    nothing is owed then. Then file every owed failure, of any landing (off_path_fix_forward). A filing that raises
    is one stderr line, `placeless G7 failures not filed: <error>`, and it and the rest stay in OWED_FILE for the next
    filing; nothing escapes, so the send-back, hold, publish or refusal around it goes on."""
    host.off_path_fix_forward(team, rec, list(failures), owe_only=True)
    try:
        host.off_path_fix_forward(team, rec, [])
    except Exception as e:
        print(f"placeless G7 failures not filed: {e}", file=host.sys.stderr)
