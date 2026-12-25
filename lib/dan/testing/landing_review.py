"""Review team records live on the same fake disk as the queue and finding files."""
import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

from dan.fakes.proc import FakeProc
from dan.timefmt.stamp import stamp


def review_case(files):
    root = files.home
    for name in ("wo", "reviews", "queue", "findings"):
        files.ensure_folder(root / name)
    cfg = {}

    def wo_file(wo):
        return root / "wo" / f"{wo}.json"

    def save_record(path, row):
        files.write_text(path, json.dumps(row, indent=1) + "\n")

    def die(reason, code=5):
        raise SystemExit(code)

    team = SimpleNamespace(
        dir=root, root=root, repo=root / "repo", manifest=root / "team.toml", cfg=cfg, c=cfg.get,
        m={"assistants": [{"name": "Perkins"}, {"name": "Nagatha"}]}, lab=False,
        landing="landing", integration="integration", notify=Mock(), log=Mock(), wo_file=wo_file,
        wo=lambda name: json.loads(files.read_text(wo_file(name))),
        save_wo=lambda rec: save_record(wo_file(rec["wo"]), rec),
    )
    clock = files.clock
    ports = SimpleNamespace(error=lambda text: print(text, file=sys.stderr), emit=print, stderr=lambda: sys.stderr, environment=dict, files=files, clock=clock, proc=FakeProc(clock, files=files),
                            now=lambda: stamp(clock.now()), save_record=save_record, die=die, GATE=3,
                            MADE_BY="Made-By: codeteam-land")
    return team, ports
