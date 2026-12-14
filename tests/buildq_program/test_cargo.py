"""The cargo entry preserves incremental rebuilds in an offline workspace."""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest


def cargo_workspace(root: Path) -> Path:
    """Writes a two-crate cargo workspace under root (lib `base`, bin `app` using base::value()) and returns root."""
    (root / "Cargo.toml").write_text('[workspace]\nmembers = ["base", "app"]\nresolver = "2"\n')
    for name, deps in (("base", ""), ("app", '\n[dependencies]\nbase = { path = "../base" }\n')):
        (root / name / "src").mkdir(parents=True)
        (root / name / "Cargo.toml").write_text(f'[package]\nname = "{name}"\nversion = "0.1.0"\nedition = "2021"\n{deps}')
    (root / "base/src/lib.rs").write_text('pub fn value() -> u32 { 42 }\n')
    (root / "app/src/main.rs").write_text('fn main() { println!("{}", base::value()); }\n')
    return root


@pytest.mark.skipif(not shutil.which("cargo"), reason="no cargo on PATH")
def test_offline_rebuild(tmp_path):
    root = cargo_workspace(tmp_path)
    env = dict(os.environ, CARGO_TERM_VERBOSE="true", CARGO_TERM_COLOR="never", RUSTC_WRAPPER="",
               CODETEAM_SLOT_HELD="1", CARGO_TARGET_DIR=str(root / "target"), CARGO_NET_OFFLINE="true")
    cmd = [str(Path(__file__).resolve().parents[2] / "bin" / "cargo"), "build", "--workspace"]
    first = subprocess.run(cmd, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    second = subprocess.run(cmd, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    rustc_lines = re.findall(r"^\s*Running\b.*\brustc\b.*$", first.stdout, re.MULTILINE)
    for label, ok, output in (
        ("first cargo build succeeds", first.returncode == 0, first.stdout),
        ("first cargo build runs rustc without sccache", bool(rustc_lines) and
         all("sccache" not in line.lower() for line in rustc_lines), first.stdout),
        ("second cargo build succeeds", second.returncode == 0, second.stdout),
        ("second cargo build reports both units fresh", "Fresh base v" in second.stdout and
         "Fresh app v" in second.stdout, second.stdout),
    ):
        assert ok, (label, output)
