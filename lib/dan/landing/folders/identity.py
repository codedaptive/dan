import json
from dataclasses import dataclass
from pathlib import Path

from dan.landing.shared.commands import die
from dan.model.errors import GitError
from dan.model.git import Worktree
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


@dataclass(frozen=True)
class _Identity:
    zone: str
    wo: str
    tree: Path
    workspace: str | None
    registration: Worktree | None


def _record(ports: LandingPorts, team: Team, wo: str) -> dict:
    live = team.wo_file(wo)
    if ports.files.exists(live):
        return team.wo(wo)
    retired = live.with_suffix('.retired.json')
    return json.loads(ports.files.read_text(retired)) if ports.files.exists(retired) else {}


def _candidates(ports, root, wo, rec, trees):
    resolve = ports.files.resolve
    candidates = {(p.parent.name, resolve(p)) for p in ports.files.glob(root, f'*/{wo}')
                  if p.name == wo and ports.files.is_dir(p)}
    if rec:
        candidates.add((rec.get('zone', ''), resolve(Path(rec.get('tree', '')))))
    workspace = rec.get('workspace') or f'rwt-{wo}'
    for tree in trees:
        match (tree.branch or '').split('/'):
            case ['refs', 'heads', 'req', zone, name] if name == workspace:
                candidates.add((zone, resolve(Path(tree.path))))
            case ['refs', 'heads', 'wo', zone, name] if name == wo:
                candidates.add((zone, resolve(Path(tree.path))))
    return candidates


def resolve_request(ports: LandingPorts, team: Team, ref: str) -> _Identity:
    given, _, wo = ref.rpartition(':')
    if not wo or any(part in ('.', '..') or '/' in part for part in (given, wo)):
        die(ports, f'unknown work order {ref}')
    root = team.root / 'wo'
    rec = _record(ports, team, wo)
    try:
        trees = ports.git_history.worktrees(str(team.repo))
    except GitError as error:
        die(ports, f'{ref}: cannot list worktrees: {error}')
    candidates = _candidates(ports, root, wo, rec, trees)
    zones = {zone for zone, _ in candidates}

    def refuse(reason: str) -> None:
        listing = '\n'.join(f'{z}:{wo}  {path}' for z, path in sorted(candidates))
        die(ports, f'{ref}: {reason}\n{listing}')

    if not given and len(zones) > 1:
        refuse('ambiguous work order; specify zone:wo')
    if given and rec and given != rec.get('zone'):
        refuse(f"record belongs to zone {rec.get('zone')}")
    zone = given or rec.get('zone') or next(iter(zones), '')
    tree = root / zone / wo
    resolve = ports.files.resolve
    if rec and (not zone or not rec.get('tree') or resolve(Path(rec['tree'])) != resolve(tree)):
        refuse(f'record does not name the expected folder {tree}')
    path = resolve(tree)
    registered = next((w for w in trees if resolve(Path(w.path)) == path), None)
    return _Identity(zone, wo, tree, rec.get('workspace'), registered)
