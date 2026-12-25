from __future__ import annotations

from dan.model.errors import HerdrError
from dan.scheduler.listed_seats import listed_seats

from .resources import Resources


class TypeAll(Resources):
    def answer_exit_dialog(self, rt, t, s, rec, dry_run):
        """Esc (Stay, the key the loop's _close_on sends to cancel an exit); nothing while the loop's record shows a
        stop still pending, or a forced stop (stop_reason "asked") it has answered or left for a person. Before the Esc,
        the loop's identity check (identity_refused) on a copy of rec: a session whose herdr pid and birth do not equal
        its recorded identity, or that has none, gets no key. Returns (the session's entry for the list of those not
        reached, True when that entry is an identity refusal, final for this run)."""
        name = f"{t.product}/{s.display}"
        if rec.get("stopping_at") and (not rec.get("exit_confirmed") or rec.get("stop_reason") == "asked"):
            return f"{name} (exit dialog: left to the loop)", False
        if dry_run:
            print(f"would press Esc on {name}'s exit dialog", file=self.ports.stdout())
            return f"{name} (exit dialog)", False
        if owner := self.identity_refused(rt, s, dict(rec), "type-all Esc"):
            return f"{name} (refused: {owner})", True
        try:
            rt.herdr.agent_send_keys(s.agent, "esc")
        except HerdrError as e:
            return f"{name} (refused: {e})", False
        print(f"pressed Esc (Stay) on {name}'s exit dialog", file=self.ports.stdout())
        return f"{name} (exit dialog)", False

    def listed(self, rt, t, st, dry_run, refused) -> dict:
        """The listed seats without a recorded address. Each seat that has one is entered in refused, where an entry
        already there stays."""
        obs = listed_seats(rt.terminals, t, st)
        for seat in t.sessions():
            if obs[seat.key][1] is None:
                continue
            del obs[seat.key]
            name = f"{t.product}/{seat.display}"
            refused.setdefault((t.product, seat.key), f"{name} (needs m4-tools-recorded-address)")
            if dry_run:
                print(f"would not type into {name}: needs m4-tools-recorded-address", file=self.ports.stdout())
        return obs

    def team_list(self, names):
        out = []
        for m in sorted(self.ports.files.glob(self.HOME / "teams", "*.toml")):
            if names and m.stem not in names:
                continue
            try:
                t = self.Team(str(m))
            except SystemExit:
                continue
            if not self.ports.files.exists(t.dir / "up") or self.ports.files.exists(t.dir / "down") or t.halted():
                continue
            out.append(t)
        return out
