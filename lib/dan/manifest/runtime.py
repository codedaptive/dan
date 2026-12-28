"""Interpret [v2] without creating a team folder or starting a session."""
from dan.manifest.save_push_state import save_push_state
from dan.manifest.unresolved import UNRESOLVED, Unresolved
from dan.model.errors import ManifestError
from dan.model.new_stored_names import NEW_STORED
from dan.model.team import RuntimeSettings

# Hours a session sits idle with nothing waiting before the loop ends it ([v2] idle_exit_h overrides). One hour:
# at six, lanes that were done sat holding their slots and folders for hours (Bob, creator #20168).
IDLE_EXIT_H = 1


def default_warm_s(cache_ttl):
    """How long after its turn ends a session's prompt cache is still warm, with a margin: 55 min on
    the 1-hour cache (every codeteam-launched session since 2026-10-25, CTX1), 4 min on the 5-minute
    one. The spend analysis measured 85-97% of the prompt cached after 5+ min idle on the 1-hour cache."""
    return 3300 if str(cache_ttl) == "1h" else 240


def runtime_settings(cfg: dict, cache_ttl: str, *, checkpoint_remote: str | None = None,
                     checkpoint_url: str | None | Unresolved = UNRESOLVED,
                     checkpoint_cause: str | None = None) -> RuntimeSettings:
    """The runtime attributes of a team. Gather and warm times are seconds, idle exit is in minutes."""
    if not isinstance(cfg, dict):
        raise ManifestError(f"[v2] must be a table, not {cfg!r}")
    save_push, save_push_reason = save_push_state(
        _flag(cfg, "save_push"), checkpoint_remote, checkpoint_url, checkpoint_cause=checkpoint_cause
    )
    return RuntimeSettings(
        herdr_session=cfg.get("herdr_session", NEW_STORED.session),
        swap_idle_min=float(cfg.get("swap_idle_min", 20)),
        blocked_alert_min=float(cfg.get("blocked_alert_min", 2)),
        poll_s=float(cfg.get("poll_s", 2)),
        gather_s=float(cfg.get("gather_s", 30)),
        warm_s=float(cfg.get("warm_s", default_warm_s(cache_ttl))),
        idle_exit_min=float(cfg.get("idle_exit_h", IDLE_EXIT_H)) * 60,
        idle_mode="clear" if cfg.get("idle_mode") == "clear" else "compact",
        typing_guard=bool(cfg.get("typing_guard", True)),
        draft_alert_min=float(cfg.get("draft_alert_min", 10)),
        patrol_min=float(cfg.get("patrol_min", 30)),
        mirror_min=float(cfg.get("mirror_min", 60)),
        mail_in_first_prompt=bool(cfg.get("mail_in_first_prompt", True)),
        retry_watchdog=bool(cfg.get("retry_watchdog", True)),
        save_push=save_push,
        save_push_reason=save_push_reason,
    )


def _flag(cfg, key):
    value = cfg.get(key, False)
    if not isinstance(value, bool):
        raise ManifestError(f"[v2] {key} must be true or false, not {value!r}")
    return value
