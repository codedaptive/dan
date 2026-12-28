"""Fresh inputs for one team, all file operations and time in memory."""
import json
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.team import FakeSeats
from dan.model.team import TeamSettings
from dan.ports.team import TeamPorts
from dan.wujiflow.save_push_answer import save_push_answer


SAVE_PUSH_OFF = save_push_answer(FakeGit(FakeClock(0)), "", {"v2": {"save_push": False}})


def team_inputs(root, *, product="fixture", lanes=(), assistants=None, cfg=None, manifest=None,
                cap="16", config=None, record=None, log=None, tool=None):
    clock = FakeClock(1_800_000_000)
    files = FakeFiles(root, clock=clock, home=root)
    path = root / "team.toml"
    values = {"product": product, "worktree_root": str(root), "repo": str(root / "repo"),
              "repo_name": product, "base": "main", "v2": {"mcp": False, **(cfg or {})},
              "lanes": [{"name": key, "path": f"pkg/{key}"} for key in lanes],
              "assistants": [{"name": k, "tier": "design", **a} for k, a in (assistants or {}).items()],
              **(manifest or {})}
    seats = FakeSeats(values, path, files, tool or Path(__file__).parents[3])
    ports = TeamPorts(files, clock, seats, root / ".claude/tasks", log or [].append)
    settings = TeamSettings(cap, Path(files.expanduser(str(config or "~/.claude.json"), strict=True)),
                            {"exists": False} if record is None else record)
    return str(path), settings, ports


def patrol_manifest(team):
    """Project seat data into the fields still consumed by the W3b patrol."""
    data = team.data
    m = data.manifest
    return SimpleNamespace(root=data.root, home=data.home, m=m, manifest=team.manifest,
                           assistants=data.assistants, repo_name=m["repo_name"], target=m.get("exchange", "exchange"),
                           lane_dir=lambda key: data.workcrews / key,
                           ledger=lambda key: team.ports.seats.launch_target(team.team_json(), key).session_dir / "ledger")


def write_tasks(ports, tasks):
    """Create task records at their specified ages, retaining a common observation time."""
    now = ports.clock.now_ns()
    for name, ident, subject, status, age_h in tasks:
        folder = ports.tasks / name
        ports.files.ensure_folder(folder)
        ports.files.write_text(folder / ".lock", "")
        ports.files.write_text(folder / ".highwatermark", ident)
        ports.clock.wall_ns = now - round(age_h * 3600 * 1_000_000_000)
        ports.files.write_text(folder / f"{ident}.json", json.dumps({
            "id": ident, "subject": subject, "description": "", "activeForm": "working",
            "status": status, "blocks": [], "blockedBy": []}))
    ports.clock.wall_ns = now
