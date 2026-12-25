from dan.hooks.zone_guard.docs_files_refusal import docs_files_refusal
from dan.hooks.zone_guard.hand_step_refusal import hand_step_refusal
from dan.hooks.zone_guard.memory_file_refusal import memory_file_refusal
from dan.hooks.zone_guard.workshop_refusal import workshop_refusal
from dan.hooks.zone_guard.wuji_record_refusal import wuji_record_refusal


def staff_refusal(ctx, path: str, destructive: bool = False) -> str | None:
    return (wuji_record_refusal(ctx, path)
            or workshop_refusal(ctx, path, destructive) or docs_files_refusal(ctx, path, destructive)
            or hand_step_refusal(ctx, path, destructive)
            or memory_file_refusal(ctx, path, "write"))
