# codechi:test zut
import pytest

from dan.zone.cargo_source_refused import cargo_source_refused


@pytest.mark.parametrize("files, target, tokens", [
    pytest.param(
        {"tests/validation/main.rs": "mod other;\n", "tests/validation/helpers/x.rs": ""},
        "crates/sink/tests/validation/helpers/x.rs",
        ("not declared", "crates/sink/tests/validation/main.rs", "mod helpers"), id="first-segment"),
    pytest.param(
        {"tests/validation/main.rs": "mod a;\n", "tests/validation/a/mod.rs": "",
         "tests/validation/a/b.rs": ""},
        "crates/sink/tests/validation/a/b.rs",
        ("not declared", "crates/sink/tests/validation/main.rs", "mod b"), id="deeper"),
])
def test_cargo_source_refused(zone_ports, crate_tree, capsys, files, target, tokens):
    for name, content in files.items():
        path = crate_tree / "crates/sink" / name
        zone_ports.files.ensure_folder(path.parent)
        zone_ports.files.write_text(path, content)
    cargo_source_refused(crate_tree, target, "unit", ports=zone_ports)
    stderr = capsys.readouterr().err
    for token in tokens:
        assert token in stderr
