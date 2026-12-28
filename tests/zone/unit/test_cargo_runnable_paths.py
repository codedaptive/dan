# codechi:test zut
import pytest

from dan.zone.cargo_runnable_paths import cargo_runnable_paths


@pytest.mark.parametrize("group, files, paths, expected", [
    pytest.param(
        "unit", {"tests/validation/main.rs": "mod concurrency;\n", "tests/validation/concurrency.rs": ""},
        ["crates/sink/tests/validation/concurrency.rs", "crates/sink/tests/flush.rs"],
        ({"crates/sink/tests/validation/concurrency.rs", "crates/sink/tests/flush.rs"},
         {"crates/sink/tests/validation/concurrency.rs": ("crates/sink", "--test validation concurrency::")}),
        id="declared"),
    pytest.param(
        "unit", {"tests/validation/main.rs": "mod other;\n", "tests/validation/concurrency.rs": ""},
        ["crates/sink/tests/validation/concurrency.rs", "crates/sink/tests/flush.rs"],
        ({"crates/sink/tests/flush.rs"}, {}), id="undeclared"),
    pytest.param(
        "unit", {"tests/validation/main.rs": "mod concurrency {\n}\n", "tests/validation/concurrency.rs": ""},
        ["crates/sink/tests/validation/concurrency.rs", "crates/sink/tests/flush.rs"],
        ({"crates/sink/tests/flush.rs"}, {}), id="inline-leaf"),
    pytest.param(
        "unit", {"tests/validation/main.rs": "", "tests/validation/mod.rs": ""},
        ["crates/sink/tests/validation/mod.rs", "crates/sink/tests/flush.rs"],
        ({"crates/sink/tests/flush.rs"}, {}), id="folder-mod-rs"),
    pytest.param(
        "unit", {"tests/validation/main.rs": "mod a;\n", "tests/validation/a/mod.rs": "mod b;\n",
         "tests/validation/a/b.rs": ""},
        ["crates/sink/tests/validation/a/b.rs"],
        ({"crates/sink/tests/validation/a/b.rs"},
         {"crates/sink/tests/validation/a/b.rs": ("crates/sink", "--test validation a::b::")}),
        id="nested-declared"),
    pytest.param(
        "integration", {"tests/validation/main.rs": "mod concurrency;\n", "tests/validation/concurrency.rs": ""},
        ["crates/sink/tests/validation/concurrency.rs", "crates/sink/tests/flush.rs"],
        ({"crates/sink/tests/validation/concurrency.rs", "crates/sink/tests/flush.rs"},
         {"crates/sink/tests/validation/concurrency.rs": ("crates/sink/tests/validation/concurrency.rs", "")}),
        id="integration-declared"),
    pytest.param(
        "integration", {"tests/validation/main.rs": "mod a;\n", "tests/validation/a/mod.rs": "mod b;\n",
                        "tests/validation/a/b.rs": ""},
        ["crates/sink/tests/validation/a/b.rs"],
        ({"crates/sink/tests/validation/a/b.rs"},
         {"crates/sink/tests/validation/a/b.rs": ("crates/sink/tests/validation/a/b.rs", "")}),
        id="integration-nested-declared"),
    pytest.param(
        "integration", {"Cargo.toml": '[package]\nname = "obs-sink"\n[[test]]\nname = "smoke"\npath = "tests/validation/smoke.rs"\n',
                        "tests/validation/smoke.rs": ""},
        ["crates/sink/tests/validation/smoke.rs"],
        ({"crates/sink/tests/validation/smoke.rs"},
         {"crates/sink/tests/validation/smoke.rs": ("crates/sink/tests/validation/smoke.rs", "")}),
        id="integration-test-root"),
    pytest.param(
        "validation", {"tests/validation/main.rs": "mod concurrency;\n", "tests/validation/concurrency.rs": ""},
        ["crates/sink/tests/validation/concurrency.rs"],
        ({"crates/sink/tests/validation/concurrency.rs"},
         {"crates/sink/tests/validation/concurrency.rs": ("crates/sink", "--test validation concurrency::")}),
        id="validation-declared"),
])
def test_cargo_runnable_paths(zone_ports, tmp_path, group, files, paths, expected):
    zone_ports.files.write_text(tmp_path / "Makefile", "test-one:\n\t@true\n")
    crate = tmp_path / "crates/sink"
    zone_ports.files.ensure_folder(crate / "tests")
    zone_ports.files.write_text(crate / "Cargo.toml", '[package]\nname = "obs-sink"\n')
    zone_ports.files.write_text(crate / "tests/flush.rs", "")
    for name, content in files.items():
        zone_ports.files.ensure_folder((crate / name).parent)
        zone_ports.files.write_text(crate / name, content)
    assert cargo_runnable_paths(tmp_path, ".", paths, group=group, ports=zone_ports) == expected
