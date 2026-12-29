from functools import partial
from types import SimpleNamespace

from dan.program.zone_rules import ZoneRules
from dan.zone.plan_legs import plan_legs
from dan.zone.real_rel import real_rel
from dan.zone.root_plan import root_plan
from dan.zone.scope_dirs import scope_dirs


def bind_zone_tool(ports):
    def tracked_files(repo, *, paths=()):
        return ports.git_index.files(repo, paths=paths)

    zone_ports = SimpleNamespace(files=ports.files, rules=ZoneRules(ports.files), env={},
                                 git=SimpleNamespace(files=tracked_files))
    ports.zone_ports = lambda: zone_ports
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=partial(scope_dirs, ports=zone_ports),
                                              plan_legs=partial(plan_legs, ports=zone_ports),
                                              root_plan=partial(root_plan, ports=zone_ports),
                                              real_rel=partial(real_rel, ports=zone_ports))
    return ports
