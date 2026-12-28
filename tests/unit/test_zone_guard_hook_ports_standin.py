# codechi:test zut
import pytest

from dan.paths.walls import Walls
from dan.program.hooks import LocalPorts
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("ports", [
    pytest.param(LocalPorts({}), id="local-ports"),
    pytest.param(hook_inputs()["ports"], id="hook-inputs"),
])
class TestHookPortsContract:
    @pytest.mark.parametrize("manifest,expected", [
        pytest.param({"land": {"generated": {"Cargo.lock": ["**/Cargo.toml"]}}},
                     {"Cargo.lock": ("**/Cargo.toml",)}, id="generated-key"),
        pytest.param({}, {}, id="empty-key"),
    ])
    def test_generated_key(self, ports, manifest, expected):
        assert ports.generated_key(manifest) == expected

    @pytest.mark.parametrize("changed,key,expected", [
        pytest.param(["a/in.txt", "b/gen.txt", "b/other.txt"],
                     {"b/gen.txt": ("a/in.txt",)},
                     (["b/gen.txt"], ["b/other.txt"]), id="crossing"),
    ])
    def test_generated_crossing(self, ports, changed, key, expected):
        walls = Walls(lane="a", zone="a", owns=(),
                      lanes={"a": {"path": "a"}, "b": {"path": "b"}}, zone_docs={})
        assert ports.generated_crossing(changed, walls, key) == expected
