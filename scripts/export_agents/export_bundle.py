"""export_bundle: builds agents-bundle/ from the agent catalog, gates it with the private-terms list, and writes it
only when the gate is clean (SPEC-branch-flow-v5.5 §24 steps 4 and 5)."""
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

from export_agents.build_bundle import build_bundle
from export_agents.catalog_commit import catalog_commit
from export_agents.export_failed import ExportFailed
from export_agents.leak_grep import leak_grep
from export_agents.load_mapping import load_mapping
from export_agents.private_terms import load_private_terms
from export_agents.write_bundle import write_bundle


def export_bundle(catalog: Path, out: Path, terms_path: Path | None) -> int:
    """Returns 0 when the bundle was written, 1 when the build failed or the gate found a private term (nothing
    written), 2 on a usage error: no terms list (terms_path, else $EXPORT_PRIVATE_TERMS), a missing terms file or no
    <out>/mapping.toml. mapping.toml is read, gated and kept byte for byte."""
    terms_path = terms_path or os.environ.get("EXPORT_PRIVATE_TERMS")
    if not terms_path or not Path(terms_path).is_file():
        print("export-agents: no private-terms list; give --private-terms PATH or set EXPORT_PRIVATE_TERMS",
              file=sys.stderr)
        return 2
    out = Path(out)
    if not (out / "mapping.toml").is_file():
        print(f"export-agents: {out / 'mapping.toml'} is missing", file=sys.stderr)
        return 2
    mapping_text, mapping = load_mapping(out)
    commit = catalog_commit(catalog)
    try:
        built, notes = build_bundle(catalog, mapping, commit)
    except ExportFailed as failed:
        print(f"export-agents: FAIL, {failed}; nothing written", file=sys.stderr)
        return 1
    manifest = {"catalog_commit": commit, "files": {path: sources for path, (_, sources) in sorted(built.items())}}
    files = {path: text for path, (text, _) in built.items()}
    gated = {**files, "mapping.toml": mapping_text, "manifest.json": json.dumps(manifest, indent=1) + "\n"}
    hits = leak_grep(gated, load_private_terms(terms_path))
    if hits:
        print("\n".join(hits), file=sys.stderr)
        print(f"export-agents: FAIL, {len(hits)} hits; nothing written", file=sys.stderr)
        return 1
    write_bundle(out, {path: text for path, text in gated.items() if path != "mapping.toml"})
    for note in notes:
        print(f"DROPPED {note}")
    rules = Counter(re.sub(r".*: ", "", note) for note in notes)
    print("dropped: " + (", ".join(f"{rule} {n}" for rule, n in sorted(rules.items())) or "none"))
    print(f"leak-grep: 0 hits over {len(gated)} files")
    return 0
