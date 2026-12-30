from __future__ import annotations

from pathlib import Path

from dan.manifest.landing import landing, landing_branch
from dan.manifest.seats import seat_name
from dan.model.without_credentials import without_credentials
from dan.paths.env_name import env_name
from dan.paths.program_name import program_name
from dan.runtime.backup_remote import backup_remote
from dan.runtime.director_line import director_line
from dan.runtime.jin_role_values import jin_role_values
from dan.runtime.lane_exchange import lane_exchange
from dan.runtime.roles_landing import history_words, landing_note
from dan.runtime.validate_role_values import validate_role_values

from .resources import Resources


class RoleValues(Resources):
    def branch_rows(self, t, lane_branch="Lane branches"):
        if landing(t):
            return (
                f"| `{t.base}` | Proven code; moved only by the landing script's publish. |\n"
                f"| `{t.integration}` | Where one approved squash at a time is landed and tested by the combined integration tests; only the "
                "landing script moves it. |\n"
                "| `zone/<zone>` | One per zone, orc included: the zone's work since "
                f"`{t.base}`; moved by `join` and `squash`, and onto the new `{t.base}` after each publish. |\n"
                f"| Request folder | One request: {history_words(self.ports.git, t)['request_folder_kind']} cut from its zone's "
                "newest commit, joined with `join`. |"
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

    def backup_note(self, t):
        mirror, refusal = backup_remote(self.ports, t, create=False)
        if refusal:
            return refusal
        if mirror:
            mirror = f"`{without_credentials(mirror)}`"
        elif not getattr(t, "mirror_remote", "none"):
            mirror = "this team's private backup mirror (made at its first backup)"
        else:
            return "This team keeps its branches local."
        return f"Every branch {program_name('codeteam')} moves is pushed to {mirror} as a backup; `{t.base}` is pushed by whoever ships it."

    def common_values(self, t):
        owner = self.process_owner(t)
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
            "session_var": env_name("CODETEAM_SESSION"),
            "say": t.cmd("say"),
            "types": ", ".join(self.MESSAGE_TYPES),
            "repo": t.repo,
            "design_wt": t.repo,
            "integration_worktree": "" if t.lab else t.int_wt(),
            "exchange_worktree": lane_exchange(t) or "",
            "push_up": t.cmd("push-up"),
            "pull_down": t.cmd("pull-down"),
            "land": self.land_cmd(t),
            "unit": t.cmd("unit"),
            "squash": t.cmd("squash"),
            "ready": t.cmd("ready"),
            "integrate": t.cmd("integrate"),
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
                "with `--detail`. "
                f"`{t.home / 'questions.md'}` is never edited by hand"
            ),
            "question_ownership": (
                f"Your status line counts only your own unresolved questions; `{question} list` shows all the team's. "
                "Yours are those whose documented origin names you or, with no documented origin, whose recorded "
                "filer is you. A documented origin is only a structured field written by codeteam-question, and none "
                "is written today; never infer an origin or owner from free text. Send the user's answer to the "
                "question's owner, if known."
            ),
            "orc_retirement": (
                f"Ask {t.designers()[0]}, the authorized designer, to retire a question that is answered or no longer "
                "needs the user."
                if t.designers()
                else f'Retire an answered question yourself with `{question} answered <ID> "<the answer>"`, and one '
                f'that no longer needs the user with `{question} withdraw <ID> --reason "<why>"`.'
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
                self.PROCESS_RULE_OTHER_TEAMS
                if owner is t
                else self.PROCESS_RULE.format(
                    orc=t.orc_name(), say=f"{self.TOOL_DIR / 'v2' / 'bin' / 'codeteam2'} say {t.manifest} general"
                )
                if owner
                else self.PROCESS_RULE_NO_OWNER.format(orc=t.orc_name())
            ),
            "backup_note": self.backup_note(t),
            "ccjin": self.CCJIN,
            "ccjin_tests": "",
            "g1_tests": (
                "the lead owns the granted turn and normally sends its test-runner to run the request's tests "
                "through `make zone-test-one`, waiting on each run until it ends; the runner returns the receipts "
                "to the lead, who passes them on; test-writers and port and mechanical coders never run tests or "
                "checks of their own; red before green stays: the runner shows each new case failing before the "
                "code changes and passing after, and both receipts go in the lead's hand-back"
            ),
            "g2_review": "does the change review",
            "lead_review": "",
            "join_rerun": "run the request checks again",
            "lead_ccjin": ", `make zone-test-one` on its granted turn, normally through its test-runner",
            **jin_role_values(t),
            **self.land_role_values(t),
            **validate_role_values(t, self.land_cmd(t)),
            **history_words(self.ports.git, t),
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
