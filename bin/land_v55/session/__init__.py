"""land_v55.session: bin/codeteam's [land] v55 and landing session, role-text, branch-audit, teardown, init (with its tiers,
worktree plan and refusal of a landing branch's checkout: init_tiers, init_worktrees, refuse_landing_checkout), status,
preflight-lookup (with its plan record: plan_record_path, record_plan), G1's plan-check (plan_findings,
land_module, its load of codeteam-land for filing findings, and plan_check),
package-ownership (R-41) and branch-sweep functions (its backup read and its GitHub-copy delete), one public function
per file named after it.

Host rule, as in land_v55/__init__.py: every file annotates a module global `host`, and its function writes each name
of bin/codeteam's namespace (functions, constants, imported modules) as `host.<name>` (landing_promotion_v55,
preflight_lookup, unowned_packages, plan_record_path and plan_findings read none); annotations are never evaluated (from __future__ import annotations) and keep bare
names. bind sets each file's `host` before the file runs, to an object that reads the namespace it is handed at call time, so a patch on
bin/codeteam reaches these functions, and two loads of bin/codeteam never share one.

bin/codeteam loads this file by path and binds these names into its own globals; codeteam-land never binds them.
package_checks.py and record_ignore_checks.py are not in FILES: codeteam-check-team loads each by path.
package_checks.py reads no host.
"""
import importlib.util
from pathlib import Path
from types import ModuleType

FILES = ("session_path_head", "session_env", "ensure_jj_config", "land_template", "landing_note",
         "landing_promotion_v55", "designer_landing", "v55_mirror", "branch_refs", "local_leftovers", "patrol_preamble",
         "remote_backup_warning", "jj_base_problem", "v55_provision", "preflight_lookup", "codegraph_run",
         "seed_index_enabled", "seed_index", "preflight_lookup_cli", "lane_start", "status_summary",
         "unowned_packages", "refuse_unowned_packages", "sweep_backups", "delete_github_copies",
         "plan_record_path", "record_plan", "plan_findings", "land_module", "plan_check",
         "init_tiers", "refuse_landing_checkout", "init_worktrees")


class _Host:
    """bin/codeteam's namespace as attributes, read at each access."""

    def __init__(self, namespace: dict) -> None:
        self._namespace = namespace

    def __getattr__(self, name: str) -> object:
        try:
            return self._namespace[name]
        except KeyError:
            raise AttributeError(name) from None


def bind(namespace: dict) -> dict:
    """Run each file as a fresh module whose host reads namespace; return {name: its function} for FILES."""
    host = _Host(namespace)
    bound = {}
    for name in FILES:
        module = _fresh(name)
        module.host = host
        module.__spec__.loader.exec_module(module)
        bound[name] = getattr(module, name)
    return bound


def _fresh(name: str) -> ModuleType:
    """A new, unrun module for <this folder>/<name>.py, not registered in sys.modules."""
    spec = importlib.util.spec_from_file_location(f"land_v55_session.{name}",
                                                  Path(__file__).resolve().parent / f"{name}.py")
    return importlib.util.module_from_spec(spec)
