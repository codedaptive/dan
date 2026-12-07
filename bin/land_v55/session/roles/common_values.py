from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def common_values(t):
    owner = host.process_owner(t)
    question = f"{host.TOOL_DIR / 'bin' / 'codeteam-question'} {t.manifest}"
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
        "deciders": ", ".join(host.deciders(t)),
        "questions": t.home / "questions.md",
        "question": question,
        "open_route": (f"send it to {t.designers()[0]} as a REQUEST on `{t.assistant_channel(t.designers()[0])}`, with the "
                       "coordinator's checks, your own and your recommendation" if t.designers() else
                       f"enter it for the user only with `{question} ask --id <ID> --problem \"<the problem>\" "
                       "[--option \"<a>\" --option \"<b>\" ...] [--pick \"<your recommendation>\"]`, the problem naming "
                       "what was checked and `--pick` your recommendation. The problem is one plain sentence saying what "
                       "the team will do if the user does not answer, or, with options (two or more, only where they "
                       "help), a problem ending in the question; detail goes in a report named with `--detail`. The "
                       f"status bar counts those lines, and `{t.home / 'questions.md'}` is never edited by hand"),
        "new_need": "goes to the designer, as one line" if t.designers() else "is entered for the user as a question, as above",
        "questions_by": (f"the designer's, written only with `{question}` (you send a question to the designer"
                         if t.designers() else
                         f"yours, written only with `{question}` (you enter each question with its `ask`"),
        "design_from": f"the user and {t.designers()[0]}" if t.designers() else "the user",
        "status_file": t.home / "status.md",
        "target": t.target, "branch_rows": host.branch_rows(t),
        "landing_note": host.landing_note(t),
        "dev_target": host.landing_branch(t) if host.landing(t) else t.integration,
        "review_note": (f" and asks {t.guard} to review it" if t.guard and t.guard_per == "push" else ""),
        # The process rule: the process owner is the team whose repo is TOOL_DIR, found from TOOL_DIR's manifests
        # (process_owner). Other teams send every process request to creator, by a say line on the owner's general
        # channel. The owner's own roles get PROCESS_RULE_CODETEAM. With no owner found: PROCESS_RULE_NO_OWNER, with
        # no say line.
        "harness_rule": (
            host.PROCESS_RULE_CODETEAM if owner is t else
            host.PROCESS_RULE.format(orc=t.orc_name(),
                                     say=f"{host.TOOL_DIR / 'v2' / 'bin' / 'codeteam2'} say {owner.manifest} general")
            if owner else host.PROCESS_RULE_NO_OWNER.format(orc=t.orc_name())),
        "backup_note": ("Every branch codeteam moves is pushed to origin as a backup; "
                        f"`{t.base}` is pushed by whoever ships it." if t.backup else
                        "This team keeps its branches local."),
        # zone-v55's G1-G3 text for a team that does not run ccjin; render_roles overrides every key but `ccjin` per lane
        # with ccjin_values on a ccjin team. Constants, so a render from these values alone needs no manifest.
        "ccjin": "ccjin",
        "ccjin_tests": "",
        "g1_tests": ("the lead's test-runner runs the request's tests (the lead briefs it and never runs or waits on "
                     "the tests itself)"),
        "g2_review": "does the change review",
        "lead_review": "",
        "join_rerun": "run G1 again",
        "lead_ccjin": "",
        **host.land_role_values(t),
        **host.history_words(t),
    }
