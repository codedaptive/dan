# codechi:test zit
from dan.integration.rit_roots import rit_roots


def test_rit_roots(tmp_path, shared_files):
    def put(path, text):
        shared_files.ensure_folder((tmp_path / path).parent)
        shared_files.write_text(tmp_path / path, text)

    put("kit/tests/a.rs", "fn rit_public() {}")
    put("kit/Tests/b.swift", "func rit_Swift() {}")
    put("web/__tests__/c.js", "function rit_js() {}")
    put("crate/lib.rs", "fn rit_private() {}")
    put("empty/tests/a.rs", "fn inherit_rit_foo() {}")
    for directory in ("target", ".build", "node_modules", ".hidden"):
        put(f"empty/tests/{directory}/match.rs", "rit_hidden")



    put("literal/tests/a.rs", "ritXname")
    rows = [
        ("test-segments-order", ["kit/Tests", "crate", "web/__tests__", "kit/tests"], "rit_",
         ["kit/Tests", "web/__tests__", "kit/tests"]),
        ("word-start-and-skips", ["empty/tests"], "rit_", []),
        ("literal-selector", ["literal/tests"], "rit.name", []),
    ]
    for case, roots, selector, expected in rows:
        assert rit_roots(tmp_path, roots, selector, files=shared_files) == expected, case
