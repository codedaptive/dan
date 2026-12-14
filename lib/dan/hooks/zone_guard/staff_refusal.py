from dan.hooks.zone_guard.docs_files_refusal import docs_files_refusal
from dan.hooks.zone_guard.workshop_refusal import workshop_refusal


def staff_refusal(ctx, path: str, destructive: bool = False) -> str | None:
    return workshop_refusal(ctx, path, destructive=destructive) or docs_files_refusal(ctx, path, destructive=destructive)
