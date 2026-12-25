from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.slot_name import SLOT
from dan.paths.env_name import env_name
from dan.policy.num import num


def wait_for_index(ports: SlotPorts, folder: str) -> None:
    start = ports.clock.monotonic()
    limit = num(ports.env.get(env_name("CODETEAM_BUILDQ_TING_WAIT")), 600.0)
    reported = False
    while not ports.ting_index.ready(folder):
        if not reported:
            ports.report(f"{SLOT}: waiting for Ting's index of {folder} before taking a ccjin slot")
            reported = True
        elapsed = ports.clock.monotonic() - start
        if elapsed >= limit:
            ports.report(f"tool fault ting-wait: Ting was not ready for {folder} after {elapsed:g} s; running wide")
            return
        ports.clock.sleep(min(5, limit - elapsed))
