"""Setup fingerprint (spec Rules: every run is fingerprinted). run.py writes it to command.json and, on a live run, to
result.json. Nothing compares fingerprints yet: the results folder that refuses a run whose fingerprint or case set
differs (spec Rules) is not built (README.md "Known limits").

The hash covers the built agent file's bytes, every other file the setup installs (rules, skills, dependent
agents), the model field, the effort field, and the harness texts that shape the run but are not installed files
(harness_texts): the verdict-only prompt line, the sandbox profile, the swift shim (rr/swiftshim.py) and the
--disallowedTools list. The shim is hashed as its template, with @REAL@ unfilled, not as the file installed in the run
root, so where swift is installed does not change the fingerprint (round 1 hashed it the same way).
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from .swiftshim import SWIFT_SHIM


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def file_names(agent_file, extra_files) -> list[tuple[str, Path]]:
    """Each extra file with its name in the fingerprint: its path relative to the deepest directory holding the
    agent file and every extra file. For a setup under <clone>/.claude that is e.g. `rules/swift.md` or
    `skills/codegraph/SKILL.md`, which stays the same across run roots (an absolute path would not)."""
    paths = [Path(p).resolve() for p in extra_files]
    root = Path(os.path.commonpath([str(Path(agent_file).resolve().parent), *(str(p.parent) for p in paths)]))
    return [(str(p.relative_to(root)), p) for p in paths]


def fingerprint(agent_file, extra_files, model, effort, harness: dict[str, str] | None = None) -> str:
    """sha256 hex of canonical JSON {"agent", "files": sorted [[name, sha256]], "model", "effort",
    "harness": sorted [[name, sha256 of the text]]}.

    Independent of the order of extra_files and of harness; changes when any byte of any file or harness text, the
    model or the effort changes. `harness` texts must not hold per-run paths (the sandbox profile takes the run's
    folders as parameters for that reason).
    """
    doc = {
        "agent": _sha256(Path(agent_file)),
        "files": sorted([name, _sha256(p)] for name, p in file_names(agent_file, extra_files)),
        "model": model,
        "effort": effort,
        "harness": sorted([k, hashlib.sha256(v.encode()).hexdigest()] for k, v in (harness or {}).items()),
    }
    canon = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canon.encode()).hexdigest()


def harness_texts(prompt_line: str, sandbox_profile: str, disallowed, swift_shim: str = SWIFT_SHIM) -> dict[str, str]:
    """The harness texts run.py fingerprints, by name: `prompt_line`, the verdict-only prompt line;
    `sandbox_profile`, the profile template (rr/sandbox.build_profile with ttys=None, holding the stand-in `@TTYS@`),
    not the run's sandbox.sb with the real terminal list; `swift_shim`, the shim template with @REAL@ unfilled; and
    `disallowed_tools`, `disallowed` joined with commas as the --disallowedTools value is. The profile template is
    not round 1's, so no fingerprint from this harness equals a round-1 fingerprint."""
    return {"prompt_line": prompt_line, "sandbox_profile": sandbox_profile, "swift_shim": swift_shim,
            "disallowed_tools": ",".join(disallowed)}
