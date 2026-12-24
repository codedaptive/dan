from pathlib import Path

from dan.policy.num import num
from dan.buildq.runner.constants import DEFAULT_BUDGET, SHARES
from dan.buildq.runner.queue_toml import queue_toml
from dan.model.queue import Config
from dan.paths.env_name import env_name


def load_config(ports, path: Path) -> Config:
    """queue.toml, each key on its own: a missing file, bad TOML, or a value of the wrong type gives that key its
    default, so a typo in the config never stops the queue."""
    return table_config(ports, queue_toml(ports, path))


def table_config(ports, data: dict) -> Config:
    table = data.get("classes") if isinstance(data.get("classes"), dict) else {}
    entries = {name: table.get(name) if isinstance(table.get(name), dict) else {} for name in SHARES}
    shares = {name: (int(num(entries[name].get("guaranteed"), guaranteed)),
                     int(num(entries[name].get("ceiling"), ceiling)))
              for name, (guaranteed, ceiling) in SHARES.items()}
    slots = data.get("ccjin_slots")
    return Config(ccjin_slots=slots if type(slots) is int and slots > 0 else Config.ccjin_slots,
                  budget=num(data.get("budget"), num(ports.env.get(env_name("CODETEAM_BUILD_BUDGET")), DEFAULT_BUDGET)),
                  swap_max=num(data.get("swap_max"), 0.9),
                  retention_hours=num(data.get("retention_hours"), 24),
                  slot_cost=num(data.get("slot_cost"), 1),
                  shares=shares,
                  land_jobs=num(data.get("land_jobs"), 6))
