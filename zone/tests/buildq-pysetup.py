"""The one setup of the build queue's integration scripts in zone/tests/integration (disk-and-gate.py, queue-sweeper.py,
slot-same-build.py), loaded with runpy.run_path: load() reads one of bin's scripts as a module, cargo_workspace() writes
a small cargo workspace. Not a test file by name, so neither pytest nor zone-tool runs it."""
import importlib.machinery
import importlib.util
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]


def load(script, name):
    """bin/<script> as a fresh module registered in sys.modules as `name` (its dataclasses look themselves up there)."""
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "bin" / script))
    module = sys.modules[name] = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


def cargo_workspace(root: Path) -> Path:
    """Writes a two-crate cargo workspace under root (lib `base`, bin `app` using base::value()) and returns root."""
    (root / "Cargo.toml").write_text('[workspace]\nmembers = ["base", "app"]\nresolver = "2"\n')
    for name, deps in (("base", ""), ("app", '\n[dependencies]\nbase = { path = "../base" }\n')):
        (root / name / "src").mkdir(parents=True)
        (root / name / "Cargo.toml").write_text(f'[package]\nname = "{name}"\nversion = "0.1.0"\nedition = "2021"\n{deps}')
    (root / "base/src/lib.rs").write_text('pub fn value() -> u32 { 42 }\n')
    (root / "app/src/main.rs").write_text('fn main() { println!("{}", base::value()); }\n')
    return root
