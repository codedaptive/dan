from dan.hooks.zone_guard.designer_seat import designer_seat


def unread_diff_refused(ctx) -> bool:
    return not designer_seat(ctx)
