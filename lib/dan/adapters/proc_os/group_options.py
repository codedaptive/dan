from dan.adapters.proc_os.kernel32_constants import CREATE_NEW_PROCESS_GROUP


def group_options(windows: bool, new_group: bool, new_session: bool) -> dict:
    if not new_group:
        return {}
    if windows:
        return {"creationflags": CREATE_NEW_PROCESS_GROUP}
    return {} if new_session else {"process_group": 0}
