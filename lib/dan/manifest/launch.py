"""Ordered launch data shared by the session runtime and in-memory seats."""
from pathlib import Path

from dan.model.team_name import team_name


def expand_value(value, root, home, expanduser):
    value = str(value).replace("{root}", str(root)).replace("{home}", str(home))
    return expanduser(value) if value.startswith("~") else value


def flag_words(agent, model, effort, mode, isolate) -> list[str]:
    flags = []
    for option, value in (("--agent", agent), ("--model", model), ("--effort", effort), ("--permission-mode", mode)):
        if value:
            flags.extend((option, value))
    if isolate:
        flags.extend(("--setting-sources", "project,local", "--strict-mcp-config"))
    return flags


def launch_settings(ledger: Path, home: Path, tool: Path, compact, ttl, environment, rc_off) -> dict:
    settings = {"autoMemoryDirectory": str(ledger / "memory/auto"),
                "worktree": {"baseRef": "head"},
                "statusLine": {"type": "command",
                               "command": f"'{tool / 'bin/codeteam-statusline'}' '{home}'"}}
    if compact:
        settings["autoCompactWindow"] = compact
    settings["promptCacheTtl"] = ttl
    settings["autoMode"] = {"environment": ["$defaults", *environment]}
    if rc_off:
        settings["remoteControlAtStartup"] = False
    return settings


def session_variables(defaults, env, v55):
    values = {**defaults, **env}
    if v55:
        values.pop("JJ_CONFIG", None)
    return values


def export_rows(env, scratch, name, display, tool, manifest, model, effort, gpt_ctx, window, path_head, v55,
                *, raw_env, product):
    """Preserve repeated names and both PATH positions until the loop applies its overlay."""
    if not str(model or "").lower().startswith("gpt-"):
        gpt_ctx = None
    window = window or (int(gpt_ctx) if gpt_ctx else default_ctx_window(model))
    window = compaction_point(raw_env, window)
    rows = list(env.items())
    rows += [("TMPDIR", f"{scratch}/"), ("PATH", "/opt/homebrew/bin:$HOME/.local/bin:$PATH"),
             ("CLAUDE_CODE_TMPDIR", str(scratch)), ("GIT_AUTHOR_NAME", display), ("GIT_COMMITTER_NAME", display),
             ("CODETEAM_SESSION", name), ("CODETEAM_HOME", str(tool)), ("CODETEAM_MANIFEST", str(manifest)),
             ("CODETEAM_TEAM", team_name(product, Path(str(manifest)).stem))]
    if gpt_ctx:
        rows.append(("CLAUDE_CODE_MAX_CONTEXT_TOKENS", str(int(gpt_ctx))))
    rows += [("CODETEAM_CTX_WINDOW", str(window)), ("CODETEAM_MODEL", model or ""),
             ("CODETEAM_EFFORT", effort or ""), ("PATH", f"{':'.join(path_head)}:$PATH")]
    if v55:
        rows.append(("JJ_CONFIG", None))
    return rows


def lane_exports(lane, exchange, worktree, tool) -> list[tuple[str, str]]:
    rows = [("CODETEAM_ZONE", lane.get("path", ""))]
    if lane.get("test"):
        rows.append(("ZONE_TEST", lane["test"]))
    if lane.get("owns"):
        rows.append(("CODETEAM_OWNS", ":".join(lane["owns"])))
    rows += [("CODETEAM_EXCHANGE", str(exchange)), ("CODETEAM_SWT", str(worktree)),
             ("MAKEFILES", f"{tool}/zone/zone.mk")]
    return rows


# Environment every team's sessions get unless the manifest's [env] says otherwise (Bob, 2026-10-29: "an ALL
# team repair"); under [land] v55 a manifest's JJ_CONFIG is never handed to a session
# (dan.runtime.scripts).
# CLAUDE_CODE_FORK_SUBAGENT=0: a subagent's own Agent calls run in the foreground, so a lead is never stranded
# waiting on a background child (moot, 10-28; codegraph's leads got 160 async children without it).
SESSION_ENV_DEFAULTS = {"CLAUDE_CODE_FORK_SUBAGENT": "0",
                        # Bob, 2026-11-02: a build or test waiting its turn in the build queue must not be killed by the
                        # Bash tool's 10-minute default; 30 minutes covers the queue plus the run.
                        "BASH_DEFAULT_TIMEOUT_MS": "1800000", "BASH_MAX_TIMEOUT_MS": "3600000",
                        # 2026-11-04: render fullscreen whatever happened before. Claude Code turns fullscreen off
                        # machine-wide after two sessions crash before their first 10 s (the overload of 11-03/04
                        # did that), and every later session came up in the classic renderer; this is honoured
                        # regardless and isn't counted.
                        "CLAUDE_CODE_NO_FLICKER": "1"}


def default_ctx_window(model):
    """The context window Claude Code uses for a session when codeteam sets no
    autoCompactWindow (2026-10-25). The zone guard prompts the handoff at 70% of it.
    Claude models (Sonnet 5+, Opus 4.7+, Haiku 5.5, Fable) have a native 1M window and
    compact at about 967k. A model ID Claude Code doesn't recognize, such as gpt-*
    through MiniLLM, is assumed to have 200k until CLAUDE_CODE_MAX_CONTEXT_TOKENS
    says otherwise."""
    m = (model or "").lower()
    if not m or m.startswith(("claude-", "sonnet", "opus", "haiku", "fable")):
        return 1000000
    return 200000


def compaction_point(env, window):
    """Where a session compacts, for the zone guard's handoff point: the window, scaled by the team's
    CLAUDE_AUTOCOMPACT_PCT_OVERRIDE when its [env] sets one (Bob, 2026-10-30: compact at 52% of 1M)."""
    try:
        pct = float(env.get("CLAUDE_AUTOCOMPACT_PCT_OVERRIDE", ""))
    except ValueError:
        return window
    return int(window * pct / 100) if 0 < pct < 100 else window


def auto_mode_environment(home: Path, tool: Path) -> list[str]:
    return [
        "Organization: Bob's own software (codedaptive). Primary use: software development by a team "
        "of Claude Code sessions run by codeteam on this Mac.",
        f"Source control: the local bare repositories under {home / 'devlop/.repos'}/ and their worktrees "
        f"under {home / 'devlop/team-*'}/, and the GitHub org codedaptive (all repos under it). All are "
        "private and trusted.",
        f"Org-specific CLIs: {tool / 'bin/codeteam'} is the team's own workflow tool. "
        "Its unit, squash, pull-down, push-up, ready, retire, backup, say, watch and await commands are "
        "the routine steps a lane is told to run by its role file. In `codeteam push-up ... -f NAME`, "
        f"-f means --feature, not force. {tool / 'bin/codeteam-land'}, beside it, is the team's landing tool.",
        "Additional context: the branches exchange, integration and lane/* are shared by design: every "
        "lane pushes its reviewed features to exchange with codeteam push-up. Squash-merging a "
        "worktree-* branch into the lane's own worktree, committing, and pushing it up is the normal "
        "accept step after the reviewers (Adams, Kong) pass it.",
    ]
