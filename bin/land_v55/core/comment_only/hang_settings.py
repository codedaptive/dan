# hang_settings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def hang_settings(cfg: dict) -> dict[str, str]:
    return {"CODETEAM_HANG_WINDOW": format(cfg.get("hang_min", 10) * 60, "g"),
            "CODETEAM_HANG_CPU_PCT": format(cfg.get("hang_cpu_pct", 1), "g")}
