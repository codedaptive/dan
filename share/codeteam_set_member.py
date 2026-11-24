"""set_member: whether a jj folder belongs to a landing set, read from land's request record, for jj_seen_changes
(zone-tool's clean check, which puts share/ on sys.path)."""

from collections.abc import Mapping
import json
import os
from pathlib import Path

import codeteam_jj
from team_jj_config import team_jj_config


def set_member(root, environ: Mapping[str, str]) -> bool:
    """True when land's record for this folder (<team>/land/wo/<folder name>.json, beside the team's jj config at
    <team>/land/jj-config.toml) is a JSON object with a non-empty "v55_set" and a "tree" naming this folder.

    A landing-set member's request folder is cut on a merge of its zone with its partner zones (SPEC v5.5 §17
    step 2), and land exempts the partners' files only for it (bin/land_v55/uncommitted.py). False when no team jj
    config is found, the record cannot be read or is not JSON, or it names no set, another tree or a tree that
    cannot be resolved (a NUL in the path)."""
    try:
        record = json.loads((team_jj_config(environ).parent / "wo" / f"{Path(root).name}.json").read_text())
    except (codeteam_jj.JjError, OSError, ValueError):
        return False
    if not isinstance(record, dict) or not record.get("v55_set") or not isinstance(record.get("tree"), str):
        return False
    try:
        return os.path.realpath(record["tree"]) == os.path.realpath(root)
    except ValueError:
        return False
