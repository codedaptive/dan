from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def exit_on_paused(what: str, e: Exception) -> None:
    """Exit 2 (CONFLICT) when ccwuji refused because a zone is paused (outcome "zone-paused": after-publish left its
    replay onto origin conflicted): print what, the paused folder and what to do, then each file to resolve there
    (paused_replay; no file lines when it answers None). Any other error returns. getattr: a JjError without a ccwuji
    answer has none."""
    answer = getattr(e, "answer", None)
    if not isinstance(answer, dict) or answer.get("outcome") != "zone-paused":
        return
    folder = answer.get("paused_folder")
    # ccwuji's own next step (cd to the folder, then ccwuji resolve with the actor it asks for), not a written-out one.
    print(f"{what}: zone paused in {folder}: its replay onto origin conflicted; next: "
          f"{answer.get('next') or 'ccwuji resolve there'}, then run this again")
    for path in (host.paused_replay(folder) or {}).get("files", ()):
        print(f"  {path}")
    host.sys.exit(host.CONFLICT)
