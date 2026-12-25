from dan.policy.num import num
from dan.buildq.runner.constants import DEFAULT_BUDGET, SHARES
from dan.model.queue import Config
from dan.paths.env_name import env_name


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
