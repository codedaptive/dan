from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from typing import ClassVar, NoReturn

from dan.landing.folders.guards import jj_failures
from dan.landing.folders.join_conflict import JoinConflict
from dan.landing.folders.rewritten_join import RewrittenJoin
from dan.landing.shared.commands import CONFLICT, GATE, LAND_TOOL_ENV, die, git, out
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


@dataclass
class RewrittenReplay:
    """A request's original inputs, held in its work-order record until the moved folder is proven equivalent."""

    KEY: ClassVar[str] = "rewritten_replay"
    tree: str
    base: str
    tip: str
    zone_tip: str
    inputs: dict[str, str]
    sides: list[str]

    @classmethod
    def pinned(cls, rec: dict) -> RewrittenReplay | None:
        return cls(**rec[cls.KEY]) if cls.KEY in rec else None

    @classmethod
    def verify_pinned(cls, ports: LandingPorts, team: Team, rec: dict) -> None:
        """Verify an already moved folder under the join lock, before any check gate reads its new HEAD."""
        if replay := cls.pinned(rec):
            with jj_failures(ports, f"join {rec['wo']}"), ports.history.zit_lock(team.repo, f"zone/{rec['zone']}"):
                if replay.verify_if_moved(ports, rec):
                    team.save_wo(rec)

    def pin(self, rec: dict) -> None:
        rec[self.KEY] = asdict(self)

    def verify_if_moved(self, ports: LandingPorts, rec: dict) -> bool:
        """False while the Wuji base and HEAD are both the pinned ones; verify the folder when the base has left.
        A HEAD that changed on the pinned base is refused with the pinned inputs kept."""
        base = ports.wuji_base(self.tree)
        if base != self.base:
            self.verify(ports, rec, base)
            return True
        head = out(ports, self.tree, "rev-parse", "HEAD")
        if head != self.tip:
            die(ports, f"not-joined {rec['wo']}: HEAD {head} is not the pinned {self.tip} and the base has not moved; "
                       "pinned inputs kept; take it to the coordinator", GATE)
        return False

    def verify(self, ports: LandingPorts, rec: dict, base: str | None) -> None:
        """Take the rebased base only when the folder holds the new inputs and the same own diff."""
        if not self.holds(ports, base, self.sides):
            die(ports, f"not-joined {rec['wo']}: rebased request does not contain the expected inputs; "
                       "pinned inputs kept; take it to the coordinator", GATE)
        self._require_same(ports, rec, base, out(ports, self.tree, "rev-parse", "HEAD"))
        rec["base"] = rec["zone_boundary"] = base
        rec[RewrittenJoin.VERIFIED] = True
        del rec[self.KEY]

    def holds(self, ports: LandingPorts, base: str | None, inputs: Iterable[str]) -> bool:
        return bool(base) and ports.git_history.is_ancestor(self.tree, base, "HEAD") and all(
            ports.git_history.is_ancestor(self.tree, side, base) for side in inputs
        )

    def preview(self, ports: LandingPorts, rec: dict) -> None:
        onto = self.zone_tip
        for side in self.sides:
            merged, conflicts = ports.git_index.merge_preview(self.tree, onto, side)
            if merged is None:
                self._conflicted(side, "\n".join(conflicts))
            onto = ports.git_index.commit_tree(self.tree, merged, (onto, side), "replay preview")
        self._require_same(ports, rec, onto, self._applied(ports, onto, self.tip, f"--merge-base={self.base}"))

    def _require_same(self, ports: LandingPorts, rec: dict, onto: str, replayed: str) -> None:
        """Refuse unless onto..replayed is the original own diff, or what that diff still adds to the consumer zone."""
        actual = self._own_diff(ports, onto, replayed)
        if actual == self._own_diff(ports, self.base, self.tip):
            return
        outstanding = self._merge(ports, self.zone_tip, self.tip, f"--merge-base={self.base}")
        if outstanding.returncode == 0 and actual == self._own_diff(
            ports, self.zone_tip, outstanding.stdout.splitlines()[0]
        ):
            return
        kept = "pinned inputs kept; " if self.KEY in rec else ""
        die(ports, f"not-joined {rec['wo']}: the own diff replayed onto {', '.join(self.sides)} differs from the "
                   f"original; not recorded; {kept}take it to the coordinator", GATE)

    def _applied(self, ports: LandingPorts, onto: str, theirs: str, *options: str) -> str:
        merged = self._merge(ports, onto, theirs, *options)
        if merged.returncode == 1:
            self._conflicted(theirs, merged.stdout)
        if merged.returncode:
            die(ports, f"replay preview: git merge-tree failed: {merged.stderr.strip()}", 1)
        return merged.stdout.splitlines()[0]

    def _conflicted(self, theirs: str, detail: str) -> NoReturn:
        print(f"conflicted replay of {theirs} in {self.tree}; nothing moved; take it to the coordinator\n{detail}")
        raise JoinConflict(CONFLICT)

    def _merge(self, ports: LandingPorts, ours: str, theirs: str, *options: str):
        return git(ports, self.tree, "merge-tree", "--write-tree", "--name-only", *options, ours, theirs, check=False)

    def _own_diff(self, ports: LandingPorts, old: str, new: str) -> list[bytes]:
        """The diff between two trees without hunk offsets or blob ids; paths, modes and content stay."""
        argv = ["git", "diff", "--binary", "--unified=0", "--inter-hunk-context=0", "--no-renames", "--no-color",
                "--no-ext-diff", "--no-textconv", old, new, "--"]
        try:
            result = ports.proc.run(argv, cwd=self.tree, env={**ports.environment(), LAND_TOOL_ENV: "1"})
        except ProcessError as error:
            die(ports, f"git diff {old} {new} failed in {self.tree}: {error}", 1)
        if result.returncode:
            die(ports, f"git diff {old} {new} failed in {self.tree}: "
                       f"{result.stderr.decode(errors='replace').strip()}", 1)
        return [b"@@" if line.startswith(b"@@") else line
                for line in result.stdout.split(b"\n") if not line.startswith(b"index ")]
