"""Citations in commit subjects follow the stamped tree's public-docs projection."""
import json
import re
from dataclasses import dataclass
from pathlib import Path

from dan.ports.landing import LandingPorts

# The public-docs check sees docs/ even after another slash, but not inside a longer name.
DOCS_PATH = re.compile(r"""(?<![A-Za-z0-9_.-])docs/([^\s`'"()<>\[\]{}|,;:]*)""")
BARE_DOCS_TAIL = re.compile(r"""[`'")\]}>,;:.!?]*(?:\s|$)""")
AGENT_GUIDE = re.compile(r"(?:AGENTS(?:_CHANGELOG)?|SKILL|CLAUDE.*)\.md")
STATIC = Path("docs/_public_static")


@dataclass(frozen=True)
class PublicDocs:
    folders: frozenset[str]
    top_level: frozenset[str]

    def cite(self, subject: str) -> str:
        return DOCS_PATH.sub(self._citation, subject)

    def _citation(self, match: re.Match[str]) -> str:
        raw = match[1]
        if not raw:
            # A bare docs/ is public, but a delimiter can hide the first path segment.
            return match[0] if BARE_DOCS_TAIL.match(match.string, match.end()) else ""
        path = raw.rstrip(".!?")
        parts = path.split("/")
        if ".." not in raw.split("/"):
            if not path or path in self.top_level:
                return match[0]
            if parts[0] in self.folders and not AGENT_GUIDE.fullmatch(parts[-1]):
                return match[0]
        return (Path(path).stem or "docs") + raw[len(path):]


def public_docs(ports: LandingPorts, tree: Path) -> PublicDocs | None:
    """Only tracked files directly under the static overlay publish at the root of docs/."""
    manifest = tree / "scripts/repo_sync/community-projection.json"
    if not ports.files.exists(manifest):
        return None
    folders = json.loads(ports.files.read_text(manifest)).get("publishDocsFolders")
    if folders is None:
        return None
    tracked = ports.git_index.files(str(tree), paths=(STATIC.as_posix(),))
    top_level = frozenset(path.name for path in map(Path, tracked) if path.parent == STATIC)
    return PublicDocs(frozenset(folders), top_level)
