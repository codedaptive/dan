import importlib.util
from collections.abc import Mapping
from pathlib import Path

CT_HOME = Path(__file__).resolve().parents[3]


def seat_name(m: Mapping, seat: str, zone: str | None = None) -> str:
    spec = importlib.util.spec_from_file_location(
        "codeteam_seat_name", CT_HOME / "share" / "codeteam_seat_name.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    seats = {key: name for key, name in m.get("seats", {}).items() if name}
    return mod.seat_name({**m, "seats": seats}, seat, zone)


def seat_is_set(m: Mapping, seat: str) -> bool:
    return bool(m.get("seats", {}).get(seat))
