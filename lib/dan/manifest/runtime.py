"""Interpret [v2] without creating a team folder or starting a session."""
from dan.model.team import RuntimeSettings

# Hours a session sits idle with nothing waiting before the loop ends it ([v2] idle_exit_h overrides). One hour:
# at six, lanes that were done sat holding their slots and folders for hours (Bob, creator #20168).
IDLE_EXIT_H = 1


def default_warm_s(cache_ttl):
    """How long after its turn ends a session's prompt cache is still warm, with a margin: 55 min on
    the 1-hour cache (every codeteam-launched session since 2026-10-25, CTX1), 4 min on the 5-minute
    one. The spend analysis measured 85-97% of the prompt cached after 5+ min idle on the 1-hour cache."""
    return 3300 if str(cache_ttl) == "1h" else 240


def runtime_settings(cfg: dict, cache_ttl: str) -> RuntimeSettings:
    """The runtime attributes of a team. Gather and warm times are seconds, idle exit is in minutes."""
    return RuntimeSettings(
        herdr_session=cfg.get("herdr_session", "codeteam"),
        swap_idle_min=float(cfg.get("swap_idle_min", 20)),
        blocked_alert_min=float(cfg.get("blocked_alert_min", 2)),
        poll_s=float(cfg.get("poll_s", 2)),
        # Seconds a message waits for others to join its prompt (bounded; 0 delivers at once).
        gather_s=float(cfg.get("gather_s", 30)),
        # A session whose turn ended within warm_s is prompted at once (its prompt cache is warm).
        # By default this follows the cache lifetime the team's sessions are launched with.
        warm_s=float(cfg.get("warm_s", default_warm_s(cache_ttl))),
        # A session idle this long with nothing waiting is ended, except those the user talks to
        # (keep_awake) and one whose pane shows a subagent's view or whose input box holds unsent text; a lane
        # ended this way gets its zone folder's build output cleaned once it has exited. 0: never.
        idle_exit_min=float(cfg.get("idle_exit_h", IDLE_EXIT_H)) * 60,
        # idle_mode "clear": an idle session files a handoff to moot and is cleared (scheduler/runtime_idle_clear.py);
        # anything else is "compact", the default, so nothing changes until a team turns it on (Bob, creator #17517).
        idle_mode="clear" if cfg.get("idle_mode") == "clear" else "compact",
        # typing_guard: hold a session's mail while its input box holds unsent text; it governs only that hold,
        # and the walk out of a subagent's view waits on a draft whatever it says. draft_alert_min: tell Bob,
        # once per episode, when unsent text or a subagent's view has held the session this long while real
        # (not ride-along) mail is queued for it.
        typing_guard=bool(cfg.get("typing_guard", True)),
        draft_alert_min=float(cfg.get("draft_alert_min", 10)),
        # v1's patrol checks, every patrol_min (0: off); findings ride along; only kinds in WAKES wake.
        patrol_min=float(cfg.get("patrol_min", 30)),
        # Mirror the team's branches to the mirror's remote this often (0: off).
        mirror_min=float(cfg.get("mirror_min", 60)),
        # Mail waiting when a session starts goes in its first prompt.
        mail_in_first_prompt=bool(cfg.get("mail_in_first_prompt", True)),
        # Claude Code's unattended retry mode: waits out 429/529 and usage limits by itself.
        retry_watchdog=bool(cfg.get("retry_watchdog", True)),
    )
