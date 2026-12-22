# codechi:test zut
import pytest

from dan.model.wuji_held_flags import held_flags


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        pytest.param({"cap_bytes": 1234567, "floor_bytes": 4321},
                     ["--cap-bytes", "1234567", "--floor-bytes", "4321"], id="cap-floor"),
        pytest.param({"formatter": {"command": ["ruff", "format"], "timeout_seconds": 30}},
                     ["--formatter", "ruff", "--formatter", "format", "--formatter-timeout", "30"], id="formatter"),
        pytest.param({"formatter": None}, [], id="formatter-null"),
        pytest.param({"save_refuse": ["*.log", "*.tmp"]},
                     ["--save-refuse", "*.log", "--save-refuse", "*.tmp"], id="save-refuse"),
        pytest.param({"save_refuse": []}, ["--save-refuse-none"], id="save-refuse-none"),
        pytest.param({"receipts": ["validation/jin/**", ".jin/**"]},
                     ["--receipts", "validation/jin/**", "--receipts", ".jin/**"], id="receipts"),
        pytest.param({"receipts": []}, ["--receipts-none"], id="receipts-none"),
        pytest.param({"moot": True}, ["--moot"], id="moot"),
        pytest.param({"moot": False}, ["--moot-off"], id="moot-off"),
        pytest.param({"origin_branch": "main", "integration_branch": "integration", "remote": "origin",
                      "zones": {"a": {"paths": ["a"]}}, "root_files": ["jin.toml"], "build_dirs": ["target"],
                      "evidence": {"land": ["approval"]}}, [], id="dan-set-keys"),
        pytest.param({}, [], id="absent"),
    ],
)
def test_held_flags(config, expected):
    assert held_flags(config) == expected
