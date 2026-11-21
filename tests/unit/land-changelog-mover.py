#!/opt/homebrew/bin/python3 -u
"""The stamp moves a document's `## Changelog` section to its changelog file: the real heading, never an example inside
a fenced code block (moot #3890, 2026-11-11: VERSIONING.md 4.1's example was taken, with the 4.2 heading after it)."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_mover", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

FENCED = """---
version: 4.3.0
---

# Versioning

## 4.1 Where entries go

A document ends with its changelog:

```markdown
## Changelog

### 1.0.0 -- 2026-01-01
```

## 4.2 Levels

Text of 4.2.

## 4.3 Stamps

Text of 4.3.

## Changelog

### 4.3.0 -- 2026-11-10

Real entry.
"""


def test_take_changelog_section():
    fenced_only = "# D\n\n~~~\n## Changelog\n~~~\n\nbody\n"
    no_section = "# D\n\nbody\n"
    cases = [
        ("fenced_example", FENCED, "### 4.3.0 -- 2026-11-10\n\nReal entry.", None,
         ("## 4.2 Levels", "## 4.3 Stamps", "Text of 4.3.", "```markdown\n## Changelog\n\n### 1.0.0"), "Text of 4.3."),
        ("later_section", "# D\n\n## Changelog\n\n- one\n\n## Notes\n\nkept\n", "- one",
         "# D\n\n## Notes\n\nkept\n", (), None),
        ("fenced_only", fenced_only, "", fenced_only, (), None),
        ("longer_fence", "# D\n\n````\n```\n## Changelog\n```\n````\n\n## Changelog\n\n- real\n",
         "- real", None, ("````\n```\n## Changelog",), None),
        ("no_section", no_section, "", no_section, (), None),
    ]
    failed = []
    for name, text, expected, exact_rest, fragments, ending in cases:
        try:
            rest, section = cl.take_changelog_section(text)
            assert section == expected
            if exact_rest is not None:
                assert rest == exact_rest
            for fragment in fragments:
                assert fragment in rest
            if ending is not None:
                assert rest.rstrip().endswith(ending)
        except Exception as exc:
            failed.append(name)
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
        else:
            print(f"  PASS {name}")
    assert not failed, f"failed rows: {', '.join(failed)}"


if __name__ == "__main__":
    import inspect
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                print(f"  PASS {name}")
            except Exception as ex:
                failed += 1
                print(f"  FAIL {name}: {type(ex).__name__}: {ex}")
    print("all passed" if not failed else f"{failed} failed")
    raise SystemExit(1 if failed else 0)
