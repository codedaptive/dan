from dan.landing.shared.commands import GATE, die


def die_if_checked_out(ports, refused):
    if refused.checked_out:
        steps = "; ".join(f"git -C {path} switch --detach" for path in refused.checked_out)
        die(
            ports,
            f"publish refused: base {refused.base} is checked out in {', '.join(refused.checked_out)}; "
            f"{steps}, then repeat the same command",
            GATE,
        )
