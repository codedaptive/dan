from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def launch_exports(t, name, display, model) -> list[tuple[str, str | None]]:
    """Every variable v1's launch script sets for a seat, in the script's order, as (name, value) with the value
    before the script quotes it (PATH keeps its $HOME and $PATH for the shell); a value of None is an `unset`.
    Session_env's entries come first, expanded. The loop's Team.seat_env takes these, less every PATH, the JJ_CONFIG
    unset and the lane block, as its shared part and adds its own."""
    exports = [(k, t.expand(v)) for k, v in host.session_env(t).items()]
    exports += [("TMPDIR", f"{t.scratchpad(name)}/"),
                # Sessions start from a login bash whose PATH puts the system Python 3.9
                # first; tools here need a current Python, Homebrew's.
                ("PATH", "/opt/homebrew/bin:$HOME/.local/bin:$PATH"),
                # Claude Code's own temp files (it appends /claude-<uid>/).
                ("CLAUDE_CODE_TMPDIR", str(t.scratchpad(name))),
                # Each session commits under its own name (Coord-<lane>, Nagatha, Orc-Moot),
                # so a commit shows which session made it. Email stays from git config.
                ("GIT_AUTHOR_NAME", display), ("GIT_COMMITTER_NAME", display),
                ("CODETEAM_SESSION", name), ("CODETEAM_HOME", str(host.TOOL_DIR)),
                # For the zone guard's hooks: the manifest to post with, the window to measure against.
                ("CODETEAM_MANIFEST", str(t.manifest))]
    # A model ID Claude Code doesn't recognize (gpt-* through MiniLLM) is assumed to
    # have 200k, which also caps every subagent the session spawns. A manifest's
    # gpt_context_tokens sets the real window for those sessions (2026-10-25).
    gpt_ctx = t.m.get("gpt_context_tokens")
    gpt = bool(gpt_ctx) and str(model or "").lower().startswith("gpt-")
    if gpt:
        exports.append(("CLAUDE_CODE_MAX_CONTEXT_TOKENS", str(int(gpt_ctx))))
    ctx_window = t.compact_window_of(name) or (int(gpt_ctx) if gpt else host.default_ctx_window(model))
    exports += [("CODETEAM_CTX_WINDOW", str(host.compaction_point(t, ctx_window))),
                # The model and effort the session launched with, for the effort-mode hook (2026-10-31).
                ("CODETEAM_MODEL", model or ""), ("CODETEAM_EFFORT", t.effort_of(name) or ""),
                # PATH starts with session_path_head's folders: under [land] v55 on jj history the jj wrapper leads,
                # so every `jj` a session runs gets the team's config (SPEC v5.5 §11), and a ccwuji team
                # (history = "ccwuji") gets no wrapper.
                ("PATH", f"{':'.join(host.session_path_head(t))}:$PATH")]
    # JJ_CONFIG is unset under every v55 team, so on jj history only the wrapper sets it (R-28 item 4).
    if host.land_v55(t):
        exports.append(("JJ_CONFIG", None))
    team_lanes = host.load_json(t.team_file, {}).get("lanes", {})
    if name in team_lanes:
        exports += _lane_exports(t, name, team_lanes[name])
    return exports


def _lane_exports(t, name, lane) -> list[tuple[str, str]]:
    """A lane seat's own variables, from its team.json entry."""
    exports = [("CODETEAM_ZONE", lane.get("path", ""))]
    if lane.get("test"):   # the lane's own zone-test command (zone.mk's ZONE_TEST)
        exports.append(("ZONE_TEST", lane["test"]))
    # More folders or files the lane owns. The zone guard reads the lane's owns from team.json first; this
    # variable is its fallback.
    if lane.get("owns"):
        exports.append(("CODETEAM_OWNS", ":".join(lane["owns"])))
    exports += [("CODETEAM_EXCHANGE", str(t.ex_wt())), ("CODETEAM_SWT", str(host.lane_wt(t, name, lane))),
                # GNU make reads MAKEFILES before the repo Makefile, so zone-test,
                # zone-test-status and warm work in every worktree of the repo.
                ("MAKEFILES", f"{host.TOOL_DIR}/zone/zone.mk")]
    return exports
