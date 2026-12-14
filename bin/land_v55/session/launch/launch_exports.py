from __future__ import annotations

from dan.manifest import launch

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def launch_exports(t, name, display, model) -> list[tuple[str, str | None]]:
    """Every variable v1's launch script sets for a seat, in the script's order, as (name, value) with the value
    before the script quotes it (PATH keeps its $HOME and $PATH for the shell); a value of None is an `unset`.
    Session_env's entries come first, expanded. The loop's Team.seat_env takes these, less every PATH, the JJ_CONFIG
    unset and the lane block, as its shared part and adds its own."""
    env = {k: t.expand(v) for k, v in host.session_env(t).items()}
    exports = launch.export_rows(env, t.scratchpad(name), name, display, host.TOOL_DIR, t.manifest,
                                 model, t.effort_of(name), t.m.get("gpt_context_tokens"), t.compact_window_of(name),
                                 host.session_path_head(t), host.land_v55(t), raw_env=getattr(t, "env", None) or {})
    lanes = host.load_json(t.team_file, {}).get("lanes", {})
    if name in lanes:
        lane = lanes[name]
        exports += launch.lane_exports(lane, t.ex_wt(), host.lane_wt(t, name, lane), host.TOOL_DIR)
    return exports
