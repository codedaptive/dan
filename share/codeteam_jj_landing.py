"""Landing: whether a squash landed on integration, where, the paths left and resolved, and the receipt files ccwuji
settled, for codeteam_jj.Landing."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


@host.dataclass(frozen=True)
class Landing:
    landed: bool
    position: str | None  # integration's commit ID after the landing, None when it did not land
    conflicts: tuple  # paths still conflicted after the union step
    resolved: tuple  # paths the union step resolved
    settled: tuple = ()  # the receipt files ccwuji's land settled (ccwuji 0.9.3's `settled`; () on 0.9.1 and on a conflict)
