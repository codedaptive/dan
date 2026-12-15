from __future__ import annotations

import fnmatch
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path, PurePosixPath

from .resources import Resources
from .team import Team

_HINT = "add /.test-record-* to the repo's info/exclude"


_GLOB_CHARS = frozenset("*?[")


class Packages(Resources):
    def package_checks(self, repo: Path, lanes: Sequence[Mapping]) -> list[tuple[bool, str, str]]:
        """One FIX row per code package folder no lane covers, or one PASS row when none, read at repo's HEAD;
        one FIX row, not a raise, when repo's tracked files cannot be listed. Rows are (ok, what, hint) for check-team's
        say."""
        try:
            lines = self.unowned_packages(repo, "HEAD", lanes)
        except (self.ports.command_error, OSError) as e:
            return [
                (
                    False,
                    f"code packages not checked: listing {repo}'s tracked files failed ({e})",
                    "check the manifest's repo",
                )
            ]
        return [(False, line, "add a lane whose path, glob or owns covers it (R-41)") for line in lines] or [
            (True, "every code package sits in a lane (R-41)", "")
        ]

    @staticmethod
    def record_ignore_checks(ignored: Callable[[str], bool]) -> list[tuple[bool, str, str]]:
        """One (ok, what, hint) row per record name for check-team's say; ignored(name) says whether git ignores that
        top-level name."""
        return [
            (bool(ignored(".test-record-x.json")), ".test-record-* (zone-tool records) ignored by git", _HINT),
            (
                bool(ignored(".test-record-preflight-plan.jsonl")),
                ".test-record-preflight-plan.jsonl (preflight-lookup's plan record) ignored by git",
                _HINT,
            ),
        ]

    def refuse_unowned_packages(self, t: Team) -> None:
        """cmd_init's refusal of a manifest with a code package folder under no lane's path (SPEC v5.5 §2, ZWT row): exit with
        unowned_packages' lines, one per folder, before init writes anything; return when every package has a lane."""
        lines = self.unowned_packages(t.repo, t.base, t.lane_specs)
        if lines:
            sys.exit("\n".join(lines))

    def unowned_packages(self, repo: Path, ref: str, lanes: Sequence[Mapping]) -> list[str]:
        """One line, `<folder> has no lane; its code would fall to the orc zone`, per code package folder tracked at ref
        (a folder below the root holding a marker of dan.hooks.zone_guard.code_package_folder) that no lane covers;
        folders relative to repo, posix, sorted; a byte of a folder name that is not UTF-8 shows as \\xNN. A lane with
        `repo` set lives in another repository and covers nothing here. An unknown ref raises CalledProcessError."""
        markers, code_package_folder = self.ports.package_rules
        # -z: without it git quotes a non-ASCII path ("caf\303\251/Cargo.toml"), which no marker name matches. Bytes,
        # decoded by os.fsdecode: a path that is not UTF-8 keeps its real bytes (as surrogates) for Path and matching.
        out = self.ports.run(
            ["git", "-C", str(repo), "ls-tree", "-r", "-z", "--name-only", ref], capture_output=True, check=True
        ).stdout
        tracked = [os.fsdecode(rel) for rel in out.split(b"\0")[:-1]]
        root = self.ports.files.resolve(Path(repo))
        folders = set()
        for rel in tracked:
            if PurePosixPath(rel).name in markers:
                folder = code_package_folder(self.ports.files, Path(repo) / rel, repo)
                if folder is not None:
                    folders.add(folder.relative_to(root).as_posix())
        patterns = [p for lane in lanes if not lane.get("repo") for p in self._lane_patterns(lane)]
        # Printed from the folder's bytes with backslashreplace, so no surrogate reaches a stream; matching used the real bytes.
        return [
            os.fsencode(folder).decode("utf-8", "backslashreplace")
            + " has no lane; its code would fall to the orc zone"
            for folder in sorted(folders)
            if not any(self._covers(p, folder) for p in patterns)
        ]

    @staticmethod
    def _lane_patterns(lane: Mapping) -> list[str]:
        """The paths and globs a lane covers: its path or glob, then each of its owns entries; "." stands for the root."""
        own = [lane[key].strip("/") or "." for key in ("path", "glob") if key in lane]
        return own + [entry.strip("/") or "." for entry in lane.get("owns", [])]

    @staticmethod
    def _covers(pattern: str, folder: str) -> bool:
        """Whether a path or glob covers folder: the root covers all; a path covers itself and what lies below it, at a
        segment boundary; a glob covers a folder whose first segments, as many as the glob has, match it."""
        if pattern == ".":
            return True
        if _GLOB_CHARS.isdisjoint(pattern):
            return folder == pattern or folder.startswith(pattern + "/")
        width = pattern.count("/") + 1
        return fnmatch.fnmatch("/".join(folder.split("/")[:width]), pattern)
