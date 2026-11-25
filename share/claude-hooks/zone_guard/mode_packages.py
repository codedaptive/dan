import os
import sys

from zone_guard.check_command import check_command
from zone_guard.config import PKG_ROUTE
from zone_guard.denied import Denied
from zone_guard.log import log
from zone_guard.unreadable_input import unreadable_input


def mode_packages(d):
    """pretool for a codeteam session the full check leaves alone (a designer, Kong, an unwalled whole-repo lane
    without orchestrator_owns): only a Bash command's package managers and du and df are judged (check_package_manager,
    check_disk_space), and a refusal, or an input the checks cannot read (unreadable_input), is printed and exits 2 as
    mode_pretool prints one. Other tools pass."""
    if d.get("tool_name") != "Bash":
        return
    try:
        check_command((d.get("tool_input") or {}).get("command", ""), d.get("cwd") or os.getcwd(), packages_only=True)
        return
    except Denied as e:
        why = str(e)
    except (ValueError, RecursionError) as e:
        why = unreadable_input(e)
    log("block", why)
    print(f"Zone guard: {why.removeprefix(PKG_ROUTE)}", file=sys.stderr)
    sys.exit(2)
