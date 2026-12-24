# codechi:test zut
from dataclasses import MISSING, fields

import pytest

from dan.ports.landing import LandingPorts


@pytest.mark.parametrize("case", ["field", "constructor", "rejects-init"])
def test_landing_ports_reach_answer(case):
    if case == "field":
        matching = [field for field in fields(LandingPorts) if field.name == "reach_answer"]
        assert len(matching) == 1
        assert matching[0].init is False
        assert matching[0].default is None
        assert matching[0].default_factory is MISSING
    elif case == "constructor":
        kwargs = dict.fromkeys((
            "files", "clock", "zone_tool_path", "here", "environment", "emit", "stderr",
            "python", "uid", "manifest_scope", "zone_tool", "find_tool", "which", "load_walls",
            "exclude_build_dirs", "graph", "ting",
        ))
        assert isinstance(LandingPorts(**kwargs), LandingPorts)
    else:
        with pytest.raises(TypeError, match="reach_answer"):
            LandingPorts(reach_answer=None)
