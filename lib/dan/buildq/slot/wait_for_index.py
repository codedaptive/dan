from dan.buildq.dependencies import SlotPorts


def wait_for_index(ports: SlotPorts, folder: str) -> None:
    reported = False
    while not ports.ting_index.ready(folder):
        if not reported:
            ports.report(f"codeteam-slot: waiting for Ting's index of {folder} before taking a ccjin slot")
            reported = True
        ports.clock.sleep(5)
