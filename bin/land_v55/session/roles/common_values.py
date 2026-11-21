from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def common_values(t):
    return {
        "product": t.product, "title": t.title, "orc": t.orc_name(), "manifest": t.manifest,
        "base": t.base, "exchange": t.exchange, "integration": t.integration,
        "general": t.general, "channels": t.root / "workcrews",
        "say": t.cmd("say"), "types": ", ".join(host.MESSAGE_TYPES),
        "repo": t.repo, "design_wt": t.repo,
        "integration_worktree": "" if t.lab else t.int_wt(),
        "exchange_worktree": "" if t.lab else t.ex_wt(),
        "push_up": t.cmd("push-up"), "pull_down": t.cmd("pull-down"),
        "land": f"{host.TOOL_DIR / 'bin' / 'codeteam-land'} {t.manifest}",
        "unit": t.cmd("unit"), "squash": t.cmd("squash"), "ready": t.cmd("ready"),
        "integrate": t.cmd("integrate"), "promote": t.cmd("promote"),
        "discard": t.cmd("discard"), "approve": t.cmd("approve"), "retire": t.cmd("retire"), "accept": t.cmd("accept"), "remove_worktree": t.cmd("remove-worktree"),
        "backup_cmd": t.cmd("backup"), "snapshot": t.cmd("snapshot"),
        "drop": t.cmd("drop"), "status": t.cmd("status"), "plan_check": t.cmd("plan-check"),
        "builder": t.builder or t.orc_name(), "guard": t.guard or t.orc_name(),
        "guard_ledger": str(t.ledger(t.guard)) if t.guard else "",
        "launch": t.cmd("launch"), "sleep_cmd": t.cmd("sleep"), "watch": t.cmd("watch"), "cmd_await": t.cmd("await"),
        "link_guides": t.cmd("link-guides"),
        "spec_authors": ", ".join(t.spec_authors()),
        "designer": (t.designers() or [t.orc_name()])[0],
        "designer_channel": (t.assistant_channel(t.designers()[0]) if t.designers() else t.general),
        "rulings": t.rulings, "deciders": ", ".join(host.deciders(t)),
        "questions": t.home / "questions.md",
        "question": f"{host.TOOL_DIR / 'bin' / 'codeteam-question'} {t.manifest}",
        "settled": t.home / "settled.md",
        "open_route": (f"send it to {t.designers()[0]} as a REQUEST on `{t.assistant_channel(t.designers()[0])}`, with the "
                       "coordinator's checks, your own and your recommendation" if t.designers() else
                       f"add one line to `{t.home / 'questions.md'}`, oldest first, starting `- `, with a short id, the "
                       "question, your recommendation and `checked:` naming what was checked; the status bar shows the "
                       "user the oldest one"),
        "status_file": t.home / "status.md",
        "target": t.target, "branch_rows": host.branch_rows(t),
        "landing_note": host.landing_note(t),
        "dev_target": host.landing_branch(t) if host.landing(t) else t.integration,
        "review_note": (f" and asks {t.guard} to review it" if t.guard and t.guard_per == "push" else ""),
        # The harness rule (decision 92): every team but codeteam, whose product is the harness.
        # The process rule (decisions 92, 231; Bob 2026-11-07): process is team codeteam's, everywhere, and comes to
        # Bob through it. codeteam's own orchestrator gets the other half: bring each request to Bob before any work.
        "harness_rule": (host.PROCESS_RULE_CODETEAM if t.product == "codeteam" else host.PROCESS_RULE.format(
            orc=t.orc_name(), say=f"{host.TOOL_DIR / 'v2' / 'bin' / 'codeteam2'} say {host.TOOL_DIR / 'teams' / 'codeteam.toml'} general")),
        "backup_note": ("Every branch codeteam moves is pushed to origin as a backup; "
                        f"`{t.base}` is pushed by whoever ships it." if t.backup else
                        "This team keeps its branches local."),
        **host.land_role_values(t),
    }
