"""Template: one real jj/Git sandbox built once per module and restored before each row.

`_template(patch, seed, build)` builds a sandbox with test_codeteam_jj_real_sandbox.py's `_built_sandbox`, runs
`made = build(box)` once, and saves a copy of the sandbox's root. It yields `restore`: each `with restore() as (box,
made)` deletes the root and copies the saved tree back, so every row starts from exactly the state the build made,
and runs the row inside `_user_config_kept` so each row keeps the R-27 check.

The copy goes back to the same root, never to a new one: jj workspaces and git worktrees store absolute paths (a
secondary workspace's .jj/repo, a worktree's .git file, origin's url), so a sandbox copied to another path would point
into the saved one. shutil.copytree with symlinks=True keeps modes and mtimes, and commit and change IDs are the same in
the copy.

This is a helper, not a test file: its name starts test_codeteam_ because the shared lane's walls allow that name
here, so pytest collects it and finds no tests. It loads the sandbox module by path under its own name.
"""
from contextlib import contextmanager
import importlib.util
from pathlib import Path
import shutil
import tempfile

_SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_real_template_sandbox", Path(__file__).resolve().parent / "test_codeteam_jj_real_sandbox.py",
)
_sandbox = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_sandbox)


@contextmanager
def _template(patch, seed, build):
    """Yield restore, a context manager yielding (box, made): box restored to the state build(box) left, made what
    build returned. The env is set through patch, as _built_sandbox sets it; both folders go when the block ends."""
    with _sandbox._built_sandbox(patch, seed) as box:
        made = build(box)
        with tempfile.TemporaryDirectory(dir=_sandbox.TEAM_ROOT / "sandbox", prefix="jj-folders-template-") as temp:
            saved = Path(temp) / "root"
            shutil.copytree(box.root, saved, symlinks=True)

            @contextmanager
            def restore():
                shutil.rmtree(box.root)
                shutil.copytree(saved, box.root, symlinks=True)
                with _sandbox._user_config_kept(Path.home() / ".config" / "jj", box.root):
                    yield box, made

            yield restore
