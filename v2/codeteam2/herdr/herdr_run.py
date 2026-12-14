"""Herdr.run, bound in Herdr's class body (herdr/herdr.py)."""
import json
import subprocess
import time

from .constants import HERDR_BIN, HERDR_RUN_TIMEOUT_S
from dan.model.errors import HerdrError

_NON_ACTIONS = frozenset({
    ("pane", "list"), ("agent", "list"), ("workspace", "list"), ("tab", "list"),
    ("pane", "read"), ("agent", "read"), ("agent", "get"), ("pane", "process-info"),
    ("notification", "show"), ("pane", "report-metadata"),
})


def run(self, *args, timeout: float | None = HERDR_RUN_TIMEOUT_S, raw=False):
    """Run one herdr command. JSON commands return their `result`; raw ones their text."""
    try:
        r = subprocess.run([HERDR_BIN, *map(str, args)], capture_output=True, text=True,
                           env=self._env(), timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise HerdrError("timeout", f"herdr {' '.join(map(str, args[:2]))} timed out after {timeout}s") from exc
    finally:
        if args[:1] != ("status",) and args[:2] not in _NON_ACTIONS:
            self.last_action = time.monotonic()
    if raw:
        if r.returncode:
            raise HerdrError("exit", (r.stderr or r.stdout).strip()[:500])
        return r.stdout
    text = (r.stdout.strip() or r.stderr.strip())
    data = None
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                data = json.loads(line)
                break
            except ValueError:
                continue
    if data is None:
        if r.returncode:
            raise HerdrError("exit", text[:500])
        return {}
    if data.get("error"):
        e = data["error"]
        raise HerdrError(e.get("code", "error"), e.get("message", ""))
    return data.get("result", data)
