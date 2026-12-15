from __future__ import annotations

from pathlib import Path

from dan.manifest.landing import land_v55, landing
from dan.runtime.api_resume.branches import branch_leftovers

from .resources import Resources
from .team import Team

_V54 = (
    "PATROL: act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane its next queued request "
    "(sleep it first if it predates current settings). DEAD LEAD: tell the lane its lead is gone and to start a new "
    "one from the lead's worktree and the order. BLOCKED LEAD, RETRY WAIT LEAD or QUIET LEAD: the lead is alive; "
    "start no new lead in its folder. HANDED BACK LEAD: tell the lane to accept the return, or stage or close the "
    "row. LEAD NOT FOUND: ask the lane whether that lead still runs; it is not dead. SERIAL: tell the lane to start "
    "a lead for each queued request. BRANCHES: find whose they are; finished work's branches go "
    "(here and on GitHub), live work's get pushed. Lines: "
)


# Under [land] v55 the backup copies live branches to refs/backup/<branch> on GitHub,
# so patrol's text never tells the orchestrator to push them.
_V55 = _V54.replace(
    "(here and on GitHub), live work's get pushed.",
    "(here and on GitHub); live work's are copied to refs/backup/* on GitHub, never pushed to its branches.",
)


# One line per lead of a row, by the state lead_states reads from its records (SPEC-api-retry-wait §4.6).
_LEAD_LINES = {
    "dead": "{n}: DEAD LEAD on {row}: {id}, {what} (since {since})",
    "blocked": "{n}: BLOCKED LEAD on {row}: {id} waits on {what}, since {since}",
    "retry wait": "{n}: RETRY WAIT LEAD on {row}: {id}, since {since}",
    "quiet": "{n}: QUIET LEAD on {row}: {id}, {what}, since {since}",
    "handed back": "{n}: HANDED BACK LEAD on {row}: {id}, at {since}",
    "not found": "{n}: LEAD NOT FOUND on {row}: {id}",
}


class Patrol(Resources):

    def patrol_preamble(self, t) -> str:
        """The patrol post's instructions up to its lines; v5.5 is one replace on v5.4, so the two cannot drift apart."""
        return _V55 if land_v55(t) else _V54

    def _has_lead(self, t: Team, n: str, wts: str) -> bool:
        """A queued row's lead: an agent- token in its tree field, or an id there that resolves to a tree."""
        ids = [i.strip() for i in wts.split(",") if i.strip() not in ("", "-")]
        return any(i.startswith("agent-") for i in ids) or bool(ids and self._lead_paths(t, n, ids))

    def cmd_patrol(self, t: Team, args):
        """Cron, every 30 minutes. Find what Orc would otherwise learn only by asking:
        coordinators idle with open work (a queued request or a dead lead), each lead's
        state as its records show it among its coordinator's helpers as it runs now (a
        handed-back lead names the return; a lead not there is LEAD NOT FOUND, never
        dead), and awake lanes with a queued request no lead has taken up, whatever
        else runs. Posts one REQUEST to the orchestrator when there is something new
        to act on; silent otherwise."""
        team = self.load_team(t)
        reg = self.load_json(self.registry_file(t), {})
        now = self.ports.clock.now()
        flags = []
        for n, r in sorted(team["lanes"].items()):
            e = reg.get(n, {})
            rows, active, dead, parked, queued, states = self.lane_states(t, n, r, now, e.get("transcript"))
            if not rows:
                continue
            returned = [
                row for row, leads in states.items() if leads and all(lead[1] == "handed back" for lead in leads)
            ]
            quiet = self.transcript_quiet_min(e, now)
            awake = e.get("state") == "awake" and self._rt().alive(e.get("pid"))
            if awake and quiet is not None and quiet >= self.PATROL_IDLE_MIN and not active and (queued or dead):
                flags.append(
                    f"{n}: IDLE WITH WORK, quiet {quiet:.0f} min, {len(queued)} queued ({', '.join(queued[:3])})"
                )
            flags += [
                _LEAD_LINES[kind].format(n=n, row=row, id=lead, what=what, since=since)
                for row, leads in states.items()
                if row in active or row in dead or row in returned
                for lead, kind, what, since in leads
            ]
            unled = [row[0] for row in rows if row[1] == "queued" and not self._has_lead(t, n, row[2])]
            if awake and unled and not (quiet is not None and quiet >= self.PATROL_IDLE_MIN):
                flags.append(
                    f"{n}: SERIAL, {len(active)} lead running and {len(unled)} queued with no lead ({', '.join(unled[:4])})"
                )
            if parked:
                # The patrol skips a waiting row by any WAIT_STAGE word ('waits for' among them) on every team, and by an
                # awaited feature the stage names (_row_waits); only a team without the landing tool awaits a feature.
                hint = (
                    'stage it "waits for <what>"'
                    if landing(t)
                    else 'stage it "waits for <what>", or await its feature and stage it "waiting <feature>"'
                )
                flags.append(
                    f"{n}: {parked} ledger row(s) past queued with no live lead for a day or more; close or "
                    f"requeue them (a row that waits on purpose: {hint}; a running lead's row names its tree)"
                )
            if not awake and queued and not self.waiting_files(t, n):
                flags.append(f"{n}: ASLEEP WITH WORK, {len(queued)} queued and nothing in its inbox to wake it")
        # Bob's branch rule (2026-10-23): leftovers are reported the day they appear.
        try:
            el, er, um, *_ = branch_leftovers(self, t, team)
            if el or er or um:
                flags.append(
                    f"BRANCHES: {len(el)} here and {len(er)} on GitHub outside the rule, {len(um)} not mirrored "
                    f"(codeteam branch-audit lists them): " + ", ".join((el + er + um)[:6])
                )
        except Exception as e:  # a patrol must not fail on the audit
            self.say_line(f"patrol: branch audit skipped ({type(e).__name__}: {e})")
        mark = t.home / "patrol-last.json"
        prev = set(self.load_json(mark, []))
        new = [f for f in flags if f not in prev]
        if args.dry_run:
            # A dry run must not move the marker, or the next real patrol skips these lines.
            print("\n".join(flags) or "nothing to act on", file=self.ports.stdout())
            return
        self.save_json(mark, flags)
        if not new:
            return
        text = self.patrol_preamble(t) + " | ".join(new)
        self.post(t, t.general, self.IDLE_SENDER, "REQUEST", t.orc_name(), text)
        print(f"patrol: posted {len(new)} new line(s) to {t.orc_name()}", file=self.ports.stdout())

    def done_quiet_min(self, t, team, n, e, now):
        """Minutes a lane has been done and quiet, or None while it has anything to do:
        a running lead (a lead in the retry wait, blocked, quiet or not found among the
        coordinator's helpers as it runs now, a row with a tree and no lead token, or with
        neither and an order under a day old), a dead lead (a record of its end, at any age
        while its tree exists, else in the last day), queued work, unread mail,
        or activity in the last SWAP_IDLE_MIN minutes. Await-matching rows do not block sleep;
        once the other conditions are met, push-up's NOTE can wake the lane when the feature is ready."""
        if n not in team["lanes"] or e.get("state") != "awake" or e.get("pending_exit"):
            return None
        if not self._rt().alive(e.get("pid")) or self.waiting_files(t, n):
            return None
        _, active, dead, _, queued = self.lane_work(t, n, team["lanes"][n], now, e.get("transcript"))
        if active or dead or queued:
            return None
        quiet = min(
            x for x in [(now - self.last_activity(t, n, e)) / 60, self.transcript_quiet_min(e, now)] if x is not None
        )
        return quiet if quiet >= self.SWAP_IDLE_MIN else None

    def oldest_waiting(self, t, n):
        """mtime of the oldest message waiting for n: the line is first come, first served."""
        times = []
        for f in self.waiting_files(t, n):
            try:
                times.append(self.ports.files.info(f).mtime)
            except OSError:
                pass
        return min(times) if times else None

    def swap_out(self, t, team, n, now):
        """/exit a done lane to free its slot; True once it is asleep. Never a kill:
        a lane that does not leave keeps its slot and the tick's idle rules apply."""
        reg = self.load_json(self.registry_file(t), {})
        e = reg.get(n, {})
        if self.done_quiet_min(t, team, n, e, now) is None:
            return False
        if not self.type_checked(t, team, n, e, "/exit", stop=True):
            return False
        rt = self._rt()
        if not rt.wait_gone(e["pid"], 3):
            self.type_checked(t, team, n, e, "", stop=True)
        if not rt.wait_gone(e["pid"], 15):
            self.say_line(f"{n}: did not exit for the lane cap; left awake")
            return False
        with self.registry_txn(t) as fresh:
            if fresh.get(n, {}).get("launched_at") == e.get("launched_at"):
                self.put_to_sleep(t, team, n, fresh[n], "lane cap swap")
        return True

    def transcript_quiet_min(self, e, now):
        tr = e.get("transcript")
        return (now - self.ports.files.info(Path(tr)).mtime) / 60 if tr and self.ports.files.exists(Path(tr)) else None
