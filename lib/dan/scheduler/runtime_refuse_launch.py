from typing import TYPE_CHECKING

from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.team import Session

if TYPE_CHECKING:
    from .runtime import Runtime


def refuse_launch(rt: "Runtime", s: Session, st: dict, fresh: dict, refusal: str) -> None:
    record = fresh.setdefault(s.key, {})
    repeated = record.get("launch_refused") == refusal
    record["launch_refused"] = refusal
    rt.team._write_state(fresh)
    st.setdefault(s.key, {})["launch_refused"] = refusal
    if repeated:
        return
    rt.herdr.notify(f"codeteam {rt.team.product}: {s.display} launch refused", refusal)
    if s.key != "orc":
        rt.store.add("general", "codeteam", "NOTE", seat_name(rt.team.data.manifest, "orchestrator"), "orc", refusal)
    rt.log(f"launch refused: {refusal}")
