"""exited_idle_lanes: the sessions marked for a clean after an idle exit that have now exited."""


def exited_idle_lanes(status: dict, st: dict) -> list[str]:
    """Sorted keys whose state record has a truthy clean_on_exit (Runtime.stop's idle /exit to a lane) and whose
    herdr status is "absent" or missing (herdr no longer shows it)."""
    return sorted(k for k, rec in st.items() if rec.get("clean_on_exit") and status.get(k, "absent") == "absent")
