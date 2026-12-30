"""Review team records live on the same fake disk as the queue and finding files."""
import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

from dan.fakes.proc import FakeProc
from dan.timefmt.stamp import stamp
from dan.testing.landing_folders import install_make
from dan.testing.landing_open_orders import MemoryOpenOrders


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
        m={"assistants": [{"name": "Perkins"}, {"name": "Nagatha"}]}, lab=False, v55=False,
        landing="landing", integration="integration", notify=Mock(), log=Mock(), wo_file=wo_file,
        wo=lambda name: json.loads(files.read_text(wo_file(name))),
        save_wo=lambda rec: save_record(wo_file(rec["wo"]), rec),
    )
    clock = files.clock
    ports = SimpleNamespace(error=lambda text: print(text, file=sys.stderr), emit=print, stderr=lambda: sys.stderr, environment=dict, files=files, clock=clock, proc=FakeProc(clock, files=files),
                            now=lambda: stamp(clock.now()), save_record=save_record, die=die, GATE=3,
                            MADE_BY="Made-By: ccdan land", home=root, pid=101)
    ports.open_orders = MemoryOpenOrders(ports)
    install_make(ports)
    return team, ports


def landing_set_log(members, *, named=True):
    """A three-member landing between two lone landings and a promotion, before or after D368."""
    orders = ["before", *members, "tooling"]
    rows = [{"wos": [wo], "hash": commit, **({"set": members} if named and wo in members else {})}
            for wo, commit in zip(orders, ("f47", "d5e", "e20", "db0", "d15"), strict=True)]
    rows.append({"promote": "f47", "to": "develop"})
    return "".join(json.dumps(row) + "\n" for row in rows)
