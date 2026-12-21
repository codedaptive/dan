from __future__ import annotations

from pathlib import Path

from dan.manifest.landing import land_v55, landing, landing_branch
from dan.manifest.seats import seat_name
from dan.runtime.backup_remote import backup_remote
from dan.runtime.director_line import director_line
from dan.runtime.roles_landing import history_words, landing_note
from dan.runtime.validate_role_values import validate_role_values

from .resources import Resources


class RoleValues(Resources):
    history_words = staticmethod(history_words)

    def branch_rows(self, t, lane_branch="Lane branches"):
        # SPEC v5.5 §2, §5 step 3, §7 step 1: no landing branch; each zone, orc included, has its zone/<zone> bookmark.
        if landing(t) and land_v55(t):
            return (
                f"| `{t.base}` | Proven code; moved only by the landing script's publish (G8). |\n"
                f"| `{t.integration}` | Where one approved squash at a time is landed and tested (G6-G7); only the "
                "landing script moves it. |\n"
                "| `zone/<zone>` | One per zone, orc included: the zone's work since "
                f"`{t.base}`; moved by `join` and `squash`, and onto the new `{t.base}` after each publish. |\n"
                f"| Request folder | One request: {self.history_words(t)['request_folder_kind']} cut from its zone's "
                "newest commit, joined with `join`. |"
            )
        if self.lab_lands(t):
            # A lab lands on its base itself: codeteam-land's integration and landing are the base (Designer-Aimodel
            # #6794 via creator #4277, 2026-11-14: aimodel's seat text named three branches it does not have).
            return (
                f"| `{t.base}` | The lab's one branch: work lands on it directly, one work order at a time (Stage 4); "
                "a lab has no `integration` or `landing` branch. |\n"
                f"| Work order tree | One work order, cut from `{t.base}`, moved by its agent. |"
            )
        if landing(t):
            return (
                f"| `{t.base}` | Proven code; moved only by Stage 7, by fast-forward. |\n"
                f"| `{t.integration}` | A copy of `{t.base}`, fast-forwarded to it right after it moves; "
                "every work order tree is cut from it. |\n"
                f"| `{landing_branch(t)}` | Work that has landed and is not yet proven; moved only by Stage 4. |\n"
                f"| Work order tree | One work order, cut from `{t.integration}`, moved by its agent. |"
            )
        if t.lab:
            return (
                f"| `{t.base}` | Default branch; the shipping code. Lanes squash their work onto it. |\n"
                f"| {lane_branch} | One per lane, cut from `{t.base}` |\n"
                f"| `unit/<lane>/<feature>` | One per worker and feature, cut from its lane |"
            )
        return (
            f"| `{t.base}` | Default branch; the shipping code |\n"
            f"| `{t.integration}` | Cut from `{t.base}`; where the house is put in order |\n"
            f"| `{t.exchange}` | Cut from `{t.integration}`; where lanes trade work; often red |\n"
            f"| {lane_branch} | One per lane, cut from `{t.exchange}` |\n"
            f"| `unit/<lane>/<feature>` | One per worker and feature, cut from its lane |"
        )

    def common_values(self, t):
        owner = self.process_owner(t)
        mirror, refusal = backup_remote(self.ports, t, create=False)
        mirror = f"`{mirror}`" if mirror else ""
        if not mirror and not refusal and t.mirror_remote is None:
            mirror = "this team's private backup mirror (made at its first backup)"
        question = f"{self.TOOL_DIR / 'bin' / 'codeteam-question'} {t.manifest}"
        return {
            "product": t.product,
            "title": t.title,
            "orc": t.orc_name(),
            "reviewer": seat_name(t.m, "reviewer"),
            "lander": seat_name(t.m, "lander"),
            "security_reviewer": seat_name(t.m, "security_reviewer"),
            "manifest": t.manifest,
            "base": t.base,
            "exchange": t.exchange,
            "integration": t.integration,
            "general": t.general,
            "channels": t.root / "workcrews",
            "say": t.cmd("say"),
            "types": ", ".join(self.MESSAGE_TYPES),
            "repo": t.repo,
            "design_wt": t.repo,
            "integration_worktree": "" if t.lab else t.int_wt(),
            "exchange_worktree": "" if t.lab else t.ex_wt(),
            "push_up": t.cmd("push-up"),
            "pull_down": t.cmd("pull-down"),
            "land": self.land_cmd(t),
            "unit": t.cmd("unit"),
            "squash": t.cmd("squash"),
            "ready": t.cmd("ready"),
            "integrate": t.cmd("integrate"),
            "promote": t.cmd("promote"),
            "discard": t.cmd("discard"),
            "approve": t.cmd("approve"),
            "retire": t.cmd("retire"),
            "accept": t.cmd("accept"),
            "remove_worktree": t.cmd("remove-worktree"),
            "backup_cmd": t.cmd("backup"),
            "snapshot": t.cmd("snapshot"),
            "drop": t.cmd("drop"),
            "status": t.cmd("status"),
            "decide_cmd": t.cmd("decide"),
            "milestone_cmd": t.cmd("milestone"),
            "plan_check": t.cmd("plan-check"),
            "builder": t.builder or t.orc_name(),
            "guard": t.guard or t.orc_name(),
            "guard_ledger": str(t.ledger(t.guard)) if t.guard else "",
            "launch": t.cmd("launch"),
            "sleep_cmd": t.cmd("sleep"),
            "watch": t.cmd("watch"),
            "cmd_await": t.cmd("await"),
            "link_say": f"{self.TOOL_DIR / 'v2' / 'bin' / 'codeteam2'} say {t.manifest}",
            "spec_authors": ", ".join(t.spec_authors()),
            "designer": (t.designers() or [t.orc_name()])[0],
            "designer_channel": (t.assistant_channel(t.designers()[0]) if t.designers() else t.general),
            "deciders": ", ".join(self.deciders(t)),
            "questions": t.home / "questions.md",
            "question": question,
            "director": director_line(t),
            "open_route": (
                f" Send the choice to {t.designers()[0]} as one line on `{t.assistant_channel(t.designers()[0])}`, "
                "so a lasting answer goes into the spec with an ADR."
                if t.designers()
                else ""
            ),
            "new_need": (
                "goes to the designer, as one line"
                if t.designers()
                else f"is entered for the user as a question, only with `{question} ask --id <ID> --problem "
                '"<the problem>" [--option "<a>" --option "<b>" ...] [--pick "<your recommendation>"]`, '
                "the problem naming what was checked and `--pick` your recommendation. The problem is one plain "
                "sentence saying what the team will do if the user does not answer, or, with options (two or "
                "more, only where they help), a problem ending in the question; detail goes in a report named "
                "with `--detail`. The status bar counts those lines, and "
                f"`{t.home / 'questions.md'}` is never edited by hand"
            ),
            "questions_by": (
                f"the designer's, written only with `{question}` (you send a question to the designer"
                if t.designers()
                else f"yours, written only with `{question}` (you enter each question with its `ask`"
            ),
            "design_from": f"the user and {t.designers()[0]}" if t.designers() else "the user",
            "target": t.target,
            "branch_rows": self.branch_rows(t),
            "landing_note": landing_note(t),
            "dev_target": landing_branch(t) if landing(t) else t.integration,
            "review_note": (f" and asks {t.guard} to review it" if t.guard and t.guard_per == "push" else ""),
            "harness_rule": (
                self.PROCESS_RULE_CODETEAM
                if owner is t
                else self.PROCESS_RULE.format(
                    orc=t.orc_name(), say=f"{self.TOOL_DIR / 'v2' / 'bin' / 'codeteam2'} say {owner.manifest} general"
                )
                if owner
                else self.PROCESS_RULE_NO_OWNER.format(orc=t.orc_name())
            ),
            "backup_note": refusal or (
                f"Every branch codeteam moves is pushed to {mirror} as a backup; "
                f"`{t.base}` is pushed by whoever ships it."
                if mirror else "This team keeps its branches local."
            ),
            "ccjin": self.CCJIN,
            "ccjin_tests": "",
            "g1_tests": (
                "the lead's test-runner runs the request's tests (the lead briefs it and never runs or waits on "
                "the tests itself)"
            ),
            "g2_review": "does the change review",
            "lead_review": "",
            "join_rerun": "run G1 again",
            "lead_ccjin": "",
            **self.land_role_values(t),
            **validate_role_values(t, self.land_cmd(t)),
            **self.history_words(t),
        }

    def _is_tool_dir(self, repo) -> bool:
        return self.ports.files.resolve(self.expand(Path(repo))) == self.ports.files.resolve(self.expand(self.TOOL_DIR))

    def _owns_tool(self, t):
        return bool(t.m.get("tool_owner")) or self._is_tool_dir(t.repo)

    def process_owner(self, t):
        """`t` when it owns the tool (its repo is TOOL_DIR, or its manifest says `tool_owner = true`: a team that works
        in a clone of its own while the live tool runs from TOOL_DIR), else the first such team over
        TOOL_DIR/teams/*.toml, else None. Runs at every launch, so a manifest that does not load is skipped."""
        if self._owns_tool(t):
            return t
        for m in sorted(self.ports.files.glob(self.TOOL_DIR / "teams", "*.toml")):
            try:
                o = self.Team(m)
            except (SystemExit, Exception):
                continue
            if self._owns_tool(o):
                return o
        return None
