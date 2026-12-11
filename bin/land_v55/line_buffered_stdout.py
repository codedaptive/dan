from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def line_buffered_stdout() -> None:
    """Line-buffer stdout when it can be reconfigured; leave a stdout without reconfigure (a test's StringIO) alone.

    launchd sends the runners' stdout to a file, where Python block-buffers it, so without this a line reaches the
    log only when the buffer fills or at exit, not as printed."""
    if hasattr(host.sys.stdout, "reconfigure"):
        host.sys.stdout.reconfigure(line_buffering=True)
