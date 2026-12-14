"""Run one event with fresh ports and isolated event state."""
from pathlib import Path
from types import SimpleNamespace

from dan.hooks.session import Session
from dan.hooks.harness_guard.main import main as harness
from dan.hooks.zone_guard.main import main as zone
from dan.testing.hooks import tree_inputs


def run_hook(script, args=(), *, input, env, extra=None, cwd=None, configure=None):
    home = Path(env["HOME"])
    root = home.parent if script.name == "harness-guard.py" and home.name == "home" else home
    ctx = Session(**tree_inputs(root, env, input, cwd=str(cwd or home)))
    if extra:
        ctx.ports.git.config_files.update(tree_inputs(extra)["ports"].git.config_files)
    if configure:
        configure(ctx)
    try:
        if script.name == "zone-guard.py":
            status = zone(ctx, args[0])
        elif script.name == "harness-guard.py":
            status = harness(ctx)
        elif script.name == "review-record.py":
            status = review_event(ctx)
        else:
            raise ValueError(script)
    except SystemExit as stop:
        status = stop.code
    files = ctx.ports.files
    if files.exists(ctx.LOG):
        assert "error_fail_open" not in files.read_text(ctx.LOG)
    return SimpleNamespace(returncode=status or 0, stdout=ctx.stdout.getvalue(),
                           stderr=ctx.stderr.getvalue(), ctx=ctx, files=files)

def review_event(ctx):
    """Use the zone owner's row builder with fake guard storage, locks and clock."""
    from contextlib import nullcontext
    from datetime import datetime, timezone
    import json
    from unittest.mock import patch
    from zone_tool import record_review as store
    from dan.hooks.review_record.main import main

    files = ctx.ports.files

    def path(folder):
        return Path(ctx.ports.git.git_dir(folder)) / "codeteam-test-guards.json"

    def read(folder):
        guard = path(folder)
        if not files.exists(guard):
            return {}
        try:
            return json.loads(files.read_bytes(guard))
        except ValueError as error:
            raise ValueError(f"{guard}: not valid UTF-8 or JSON ({error})") from error

    def write(folder, data):
        files.write_atomic(path(folder), json.dumps(data))

    with patch.multiple(store, _guards_load_strict=read, _guards_save=write, guards_lock=nullcontext,
                        now=lambda: datetime.fromtimestamp(ctx.ports.clock.now(), timezone.utc)):
        ctx.ports.record_review = store.record_review
        return main(ctx)
