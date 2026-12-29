from __future__ import annotations

from pathlib import Path

from dan.manifest.landing import landing
from dan.runtime.director_line import director_line
from dan.runtime.roles_landing import history_words, landing_note

from .resources import Resources

RECOVERY_RULE = """
## Recovery at start, resume and compaction

You are seat `{{seat}}` of team `{{product}}`. At every start, resume and compaction, take these steps in order before
any queued work. They come before the start steps elsewhere in this file and in your agent file, and a later step
there that says to read your handoff is met by step 2. Where your setup provides it, `/seat-resume {{seat}}` asks for
this recovery (the argument is your seat key, not your display name); without it, follow the steps yourself.

1. Read the product mission in the charter.
2. Read your handoff with `{{handoff}} --read`: that manifest, no seat name added, and never from a file. You write it
   with `{{handoff}}` (text on stdin). TeamMemory keeps it under `seat/{{product}}/{{seat}}/handoff`, which names a
   stored record, not a path to open or pass to a command. An older record kept under the product's name instead of
   the team's is left as it is and is never read as yours. Validating which team wrote a handoff belongs to
   TeamMemory: do not inspect the record or its key yourself, or read anything further to settle it.
3. Where the team's memory backend is MOOT, recall this seat's own journal and the memories that bear on its work in
   this team.
4. If the handoff is missing, unreadable or older than your last recorded turn, or its provenance is unproven (its team
   is missing or is another team), or the recall fails, consult the newest earlier local transcript that you are
   authorized to read for this same team and seat, only as far as you need, and name it as your source. Do not use an
   unproven handoff; leave its record untouched. Look no wider: no other seat's or team's records or transcripts, and
   never the older record under the product's name.
5. Check what you recovered against newer instructions, the current spec and the records. A newer instruction or state
   replaces the recovered one; say what it replaced. Holds, freezes and pending questions stay in force. Do not repeat
   a send, landing, answer or filing that the records show as done.
6. Set aside any mail already visible in the prompt that started this turn, and do not act on it during recovery. End
   the recovery turn with the next unfinished action named. Then apply newer mail, that mail included, before you
   resume work.
"""

DELIVERY_OWNERSHIP = """\
**Resuming delivery.** A queued team message addressed to you can resume you. It arrives as a prompt once your turn \
has ended and your seat is ready, or in your first prompt when you are started for mail. A ride-along cannot wake a \
seat on its own. Read your saved handoff on resumption; saving it does not wake you. A scheduled check means a named \
check that is already authorized; its own completion event restarts the work. Nothing here adds a seat timer or a mail \
watcher, or changes a wake your role already has. Refer to Creator by the Creator and process routes your role already \
states, within its mail limits; nothing here grants a new permission. Correct ordinary mechanical failures only within \
scope: a tool refusal, a hold or a release limit that requires stopping still stops you, so name who acts next instead \
of working around it. A question only the user can decide does not stop the team: name the option the team works on \
meanwhile.

## Delivery ownership

An assignment remains yours until its intended outcome is delivered, explicitly cancelled, or transferred to an \
identified owner who accepts it. Reporting a failure, requesting assistance, assigning an investigation or starting a \
build does not complete an assignment.

Resolve ordinary implementation and mechanical problems within your existing authority. Continue independent work \
while dependencies are outstanding. Before ending a turn with unfinished work, establish who performs the next action \
and what will cause execution to resume. Never depend on the user returning to prompt you.

Apply this before yielding for mail or issuing a status report. Use existing handoffs, replies, scheduled checks or \
run completion notifications. Keep team mail event-driven. Preserve holds, permissions and release limits. Refer Dan \
infrastructure failures to Creator while retaining ownership of product delivery, including assigned product packaging \
and workflows."""


class RoleValues(Resources):
    history_words = staticmethod(history_words)

    @staticmethod
    def checkout_at(t, tier: str | None) -> str:
        """Where a tier's checkout stands, as role text: a landing team's design checkout is detached at the base's
        tip, any other design checkout is on the base, any other tier's is on its branch, and a seat with no tier is on
        its own branch."""
        if not tier:
            return "on its own branch"
        if tier == "design":
            return f"detached at the tip of `{t.base}`" if landing(t) else f"on `{t.base}`"
        return f"on `{t.tier_branch(tier)}`"

    def branch_rows(self, t, lane_branch="Lane branches"):
        if landing(t):
            return (
                f"| `{t.base}` | Proven code; moved only by the landing script's publish (publication). |\n"
                f"| `{t.integration}` | Where one approved squash at a time is landed and tested (landing and combined integration tests); only the "
                "landing script moves it. |\n"
                "| `zone/<zone>` | One per zone, orc included: the zone's work since "
                f"`{t.base}`; moved by `join` and `squash`, and onto the new `{t.base}` after each publish. |\n"
                f"| Request folder | One request: {self.history_words(t)['request_folder_kind']} cut from its zone's "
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

    def common_values(self, t):
        owner = self.process_owner(t)
        question = f"{self.TOOL_DIR / 'bin' / 'codeteam-question'} {t.manifest}"
        codeteam2 = self.TOOL_DIR / "v2" / "bin" / "codeteam2"
        harness_rule = (
            self.PROCESS_RULE_CODETEAM
            if owner is t
            else self.PROCESS_RULE.format(orc=t.orc_name(), say=f"{codeteam2} say {owner.manifest} general")
            if owner
            else self.PROCESS_RULE_NO_OWNER.format(orc=t.orc_name())
        )
        return {
            "product": t.product,
            "timing_rule": (
                "For timing verdicts only (SPEC-time-limits §5), round elapsed seconds down to whole tenths before "
                "reporting them or comparing them to a timing target. For example, 2.009 s counts as 2.0 s and passes "
                "a 2.0 s target. Keep raw measurements for diagnostics."
            ),
            "title": t.title,
            "orc": t.orc_name(),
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
            "base_checkout": self.checkout_at(t, "design"),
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
            "snapshot": t.cmd("snapshot"),
            "drop": t.cmd("drop"),
            "status": t.cmd("status"),
            "plan_check": t.cmd("plan-check"),
            "builder": t.builder or t.orc_name(),
            "guard": t.guard or t.orc_name(),
            "guard_ledger": str(t.ledger(t.guard)) if t.guard else "",
            "launch": t.cmd("launch"),
            "sleep_cmd": t.cmd("sleep"),
            "watch": t.cmd("watch"),
            "cmd_await": t.cmd("await"),
            "link_say": f"{codeteam2} say {t.manifest}",
            "handoff": f"{codeteam2} handoff {t.manifest}",
            "recovery_rule": RECOVERY_RULE if "v2" in t.m else "",
            "delivery_ownership": DELIVERY_OWNERSHIP,
            "director": director_line(t),
            "decide_cmd": f"{codeteam2} decide {t.manifest}",
            "decisions_cmd": f"{codeteam2} decisions {t.manifest}",
            "milestone_cmd": f"{codeteam2} milestone-status {t.manifest}",
            "spec_authors": ", ".join(t.spec_authors()),
            "designer": (t.designers() or [t.orc_name()])[0],
            "designer_channel": (t.assistant_channel(t.designers()[0]) if t.designers() else t.general),
            "deciders": ", ".join(self.deciders(t)),
            "question": question,
            "question_routing": (
                f"`{question} list` shows the team's whole list of open questions for the user. A question's owner is "
                "the seat recorded as asker on its line (`- <id> | <date> <seat> | ...`); when the line ends with an "
                "explicit `| Origin: <seat>` field that names exactly a session in this team's manifest, that seat is "
                "the owner and the recorded asker filed it for them; otherwise the recorded asker stays the owner. "
                "Nothing else decides it: never read an owner from the question's wording, and never write an "
                "`Origin:` field yourself. Route a question another seat owns by sending that seat its ID; never send "
                "one to yourself. Where your authority covers it, the moment the user answers one run "
                f'`{question} answered <ID> "<the user\'s answer>"` and send the answer to its owner if that is '
                "another seat; for one that no longer needs the user run "
                f'`{question} withdraw <ID> --reason "<why>"`. If you may not message the owner or may not run the '
                f"command, and you are not {t.orc_name()}, forward it to {t.orc_name()}. Never answer one for the "
                "user; routing or retiring a question lifts no hold and adds no authority."
            ),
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
                "with `--detail`. A seat's status bar counts only that seat's own open questions, which are kept only "
                f"through `{question}`"
            ),
            "design_from": f"the user and {t.designers()[0]}" if t.designers() else "the user",
            "status_file": t.home / "status.md",
            "target": t.target,
            "branch_rows": self.branch_rows(t),
            "landing_note": landing_note(t),
            "dev_target": t.base if self.lab_lands(t) else t.integration,
            "review_note": (f" and asks {t.guard} to review it" if t.guard and t.guard_per == "push" else ""),
            "harness_rule": harness_rule,
            "backporter_harness_rule": (
                "## Assigned downstream workflows\n\n"
                "Dan's own harness, gates and hooks stay out of your scope. The downstream `candidate.yml` and "
                "`release.yml` assigned to you are your own work, and the process rule below does not cover them: "
                "editing those two files within the assignment is not building or changing process. That is the only "
                f"exception to the rule below; every other restriction stands.\n\n{harness_rule}"
            ),
            "ccjin": self.CCJIN,
            "ccjin_tests": "",
            "g1_tests": (
                "the lead's test-runner runs the request's tests (the lead briefs it and never runs or waits on "
                "the tests itself)"
            ),
            "g2_review": "does the change review",
            "lead_review": "",
            "join_rerun": "run the request tests again",
            "lead_ccjin": "",
            **self.land_role_values(t),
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
