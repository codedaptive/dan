"""Owned entries retain paths or collapse crowded folders with their manifest."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_walls_owns import walls_owns


@pytest.mark.parametrize("owns, manifest, expected", [
    (["src/mcp", "src/sync", "src/bin", "src/db/wal-valve.ts", "src/extensions/host", "__tests__/extensions/host", "__tests__/helpers", "__tests__/fixtures",
      "__tests__/a.test.ts", "__tests__/b.test.ts", "__tests__/c.test.ts", "__tests__/d.test.ts", "__tests__/e.test.ts", "__tests__/f.test.ts", "__tests__/g.test.ts", "__tests__/h.test.ts", "__tests__/i.test.ts", "__tests__/j.test.ts", "__tests__/k.test.ts", "__tests__/l.test.ts", "__tests__/m.test.ts", "__tests__/n.test.ts", "__tests__/o.test.ts", "__tests__/p.test.ts", "__tests__/q.test.ts", "__tests__/r.test.ts", "__tests__/s.test.ts", "__tests__/t.test.ts"], "teams/codegraph.toml",
     "`src/mcp`, `src/sync`, `src/bin`, `src/db/wal-valve.ts`, `src/extensions/host`, `__tests__/extensions/host`, `__tests__/helpers`, `__tests__/fixtures`, `__tests__/`: 20 files (the lane's `owns` in teams/codegraph.toml)"),
    (["docs", "src/v1.2/", "src/a.py", "src/b.py", "src/c.py", "src/d.py", "bin", "tools", "assets", "config", "scripts", "share", "examples"], "teams/example.toml",
     "`docs`, `src/v1.2/`, `src/`: 4 files (the lane's `owns` in teams/example.toml), `bin`, `tools`, `assets`, `config`, `scripts`, `share`, `examples`"),
    ([], "teams/example.toml", ""),
    (["share/a.py", "share/b.py", "share/c.py", "share/d.py", "share/*.py", "docs"], "teams/example.toml", "`share/a.py`, `share/b.py`, `share/c.py`, `share/d.py`, `share/*.py`, `docs`"),
    (["pkg/a.py", "pkg/b.py", "pkg/c.py", "pkg/d.py", "pkg/e.py", "pkg/f.py", "pkg/g.py", "pkg/h.py", "pkg/i.py", "pkg/j.py", "pkg/k.py", "pkg/l.py"], "teams/example.toml", "`pkg/a.py`, `pkg/b.py`, `pkg/c.py`, `pkg/d.py`, `pkg/e.py`, `pkg/f.py`, `pkg/g.py`, `pkg/h.py`, `pkg/i.py`, `pkg/j.py`, `pkg/k.py`, `pkg/l.py`"),
    (["docs", "pkg/a.py", "other/one.py", "pkg/b.py", "lib", "pkg/c.py", "pkg/d.py", "pkg/e.py", "tail/one.py", "tail/two.py", "assets", "tools", "bin"], Path("teams/example.toml"),
     "`docs`, `pkg/`: 5 files (the lane's `owns` in teams/example.toml), `other/one.py`, `lib`, `tail/one.py`, `tail/two.py`, `assets`, `tools`, `bin`"),
    (["__tests__/helpers", "__tests__/helpers/a.test.ts", "readme.md", "__tests__/helpers/b.test.ts", "src", "__tests__/helpers/c.test.ts", "__tests__/helpers/d.test.ts", "docs", "bin", "share", "assets", "config", "scripts"], "teams/example.toml",
     "`__tests__/helpers`, `__tests__/helpers/`: 4 files (the lane's `owns` in teams/example.toml), `readme.md`, `src`, `docs`, `bin`, `share`, `assets`, `config`, `scripts`"),
    (["small/a.py", "small/b.py", "small/c.py", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"], "teams/example.toml", "`small/a.py`, `small/b.py`, `small/c.py`, `one`, `two`, `three`, `four`, `five`, `six`, `seven`, `eight`, `nine`, `ten`"),
    (["start", "alpha/a.py", "beta/a.py", "alpha/b.py", "beta/b.py", "middle", "beta/c.py", "alpha/c.py", "beta/d.py", "alpha/d.py", "beta/e.py", "end", "solo.txt"], "config/lane manifest.toml",
     "`start`, `alpha/`: 4 files (the lane's `owns` in config/lane manifest.toml), `beta/`: 5 files (the lane's `owns` in config/lane manifest.toml), `middle`, `end`, `solo.txt`"),
    (["share/a.py", "share/*.py", "share/b.py", "share/?.py", "share/c.py", "share/[ab].py", "docs", "bin", "tools", "src", "assets", "config", "scripts"], "teams/example.toml", "`share/a.py`, `share/*.py`, `share/b.py`, `share/?.py`, `share/c.py`, `share/[ab].py`, `docs`, `bin`, `tools`, `src`, `assets`, `config`, `scripts`"),
], ids=["host-lane", "dotted-folder", "empty", "short-mixed", "twelve", "crowded", "parent-folder", "three-files", "two-folders", "globs"])
def test_walls_owns(owns, manifest, expected):
    assert walls_owns(owns, manifest) == expected
