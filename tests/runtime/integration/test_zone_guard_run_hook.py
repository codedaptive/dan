"""Run one event with fresh ports and isolated event state."""
from pathlib import Path
from types import SimpleNamespace

from dan.hooks.session import Session
from dan.hooks.review_record.main import main as review_event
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
