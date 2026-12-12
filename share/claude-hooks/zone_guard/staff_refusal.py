from zone_guard.docs_files_refusal import docs_files_refusal
from zone_guard.workshop_refusal import workshop_refusal


def staff_refusal(path: str, destructive: bool = False) -> str | None:
    return workshop_refusal(path, destructive=destructive) or docs_files_refusal(path, destructive=destructive)
