"""The share/ modules a codeteam program loads (D558): a promote restarts a runner when any file it runs changed, and
the list of those files is read from the program's own source, not kept by hand (the hand-kept lists missed
codeteam_tm, D552's codeteam_finding_holds and D555's six build-queue modules): its import lines, the codeteam_*.py file
names it quotes (how a module loads another by path), and each module's pieces, share/<module>_*.py matched by
name."""
import re
from pathlib import Path

from dan.zone.storage import is_file

IMPORT = re.compile(r"^[ \t]*(?:import|from)[ \t]+(codeteam_\w+)", re.M)
BY_PATH = re.compile(r"[\"'](codeteam_\w+)\.py[\"']")


def program_modules(root: Path, program: str, *, ports) -> set[str]:
    """program (a path under root, such as "bin/codeteam-land") and every share/codeteam_*.py it reaches, as paths
    relative to root. A file reaches each module it imports and each share/codeteam_*.py whose file name it quotes,
    together with that module's pieces (every share/<module>_*.py, matched by name whether or not the module loads
    it); reached files are followed the same way. A module it names that is not in share/ is
    left out. A program root does not have gives the empty set."""
    if not is_file(root / program, ports=ports):
        return set()
    found, todo = {program}, [program]
    while todo:
        text = ports.files.read_text(root / todo.pop())
        for name in IMPORT.findall(text) + BY_PATH.findall(text):
            if not is_file(root / f"share/{name}.py", ports=ports):
                continue
            pieces = (p.relative_to(root).as_posix() for p in ports.files.glob(root / "share", f"{name}_*.py"))
            for path in {f"share/{name}.py", *pieces} - found:
                found.add(path)
                todo.append(path)
    return found
