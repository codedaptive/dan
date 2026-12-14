"""A team row's milestone list, shown in the deck's milestones panel: the product's <product>-milestones task list,
when `[v2] status_lists` is the boolean true."""
from collections.abc import Mapping
from typing import Any

from dan.team.task_list_env import milestones_list_id

from .read_task_list import read_task_list


def team_milestones(ports, cfg: Mapping[str, Any], product: str, tasks_root: Any) -> dict[str, list[dict[str, str]]]:
    """{"milestones": tasks} for the team row, or {} when the switch is off (tasks_root is not touched) or the
    list is missing or empty, so the row gets no key."""
    if cfg.get("status_lists") is not True:
        return {}
    tasks = read_task_list(ports, tasks_root, milestones_list_id(product))
    return {"milestones": tasks} if tasks else {}
