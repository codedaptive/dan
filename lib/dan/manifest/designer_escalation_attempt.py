from collections.abc import Mapping

from dan.model.errors import JjError
from dan.model.files import FilePath


def designer_escalation_attempt(manifest: Mapping, path: FilePath) -> int:
    """An omitted setting is 4. An invalid table or a value that is not a positive integer is a refusal."""
    work_orders = manifest.get("work_orders", {})
    if not isinstance(work_orders, dict):
        raise JjError(f"[work_orders] = {work_orders!r} in {path}: designer_escalation_attempt needs a table")
    value = work_orders.get("designer_escalation_attempt", 4)
    if type(value) is not int or value < 1:
        raise JjError(f"[work_orders] designer_escalation_attempt = {value!r} in {path}: needs a positive integer")
    return value
