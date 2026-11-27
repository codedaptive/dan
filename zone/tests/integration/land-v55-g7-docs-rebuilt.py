"""G7 checks the rebuilt public twin of a landed specification."""
import importlib
import subprocess
import sys

import pytest

setup = importlib.import_module("land-v55-sets-setup")
prepare = importlib.import_module("land-v55-docs-stamp-g8").prepare
repository_seed = setup.repository_seed
pytestmark = setup.pytestmark


def test_g7_run_rebuilds_public_docs(tmp_path, repository_seed):
    box = setup.helpers.TeamSandbox(tmp_path, repository_seed)
    box.env["CODETEAM_MANIFEST"] = str(box.manifest)
    base = "---\nversion: 8.0.0\n---\n# app\n"
    (box.repo / "app/APP_SPEC.md").write_text(base)
    twin = box.repo / "docs/_public/APP_SPEC.md"
    twin.parent.mkdir(parents=True)
    twin.write_text(base)
    box.git("add", ".")
    box.git("commit", "-qm", "governed documents")
    for branch in ("integration", "landing"):
        box.git("branch", "-f", branch, "main")
    box.git("push", "origin", "main")
    box.seed = box.git("rev-parse", "main").stdout.strip()
    box.manifest.write_text(box.manifest.read_text() + '''
[land.docs]
enabled = true
after = "cp app/APP_SPEC.md docs/_public/APP_SPEC.md"
[env]
ZONE_CHECK_CMD = "cmp app/APP_SPEC.md docs/_public/APP_SPEC.md && :"
''')
    change = prepare(box, "app", "first")
    box.land("land-change", change)
    result = subprocess.run([sys.executable, str(setup.helpers.LAND), str(box.manifest), "g7-run"],
                            cwd=box.repo, env=box.env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (box.team / "jj-integration/docs/_public/APP_SPEC.md").read_text() == base + "first\n"
    assert box.git("show", "integration:docs/_public/APP_SPEC.md").stdout == base
    # pass takes the rebuilt twin out of the folder's working copy (drop_docs_rebuild) before it publishes, and exits
    # 0; then no visible head outside ::integration (a stray working-copy commit) touches docs/_public.
    box.land("land-verdict", "pass")
    assert box.jj("log", "--no-graph", "-r", '(visible_heads() ~ ::integration) & files("docs/_public")', "-T",
                  'commit_id ++ "\n"', cwd=box.team / "jj-integration").stdout == ""


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
