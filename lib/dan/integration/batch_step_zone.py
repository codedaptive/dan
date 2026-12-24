from dan.review.attribution import compile_folder_zone, step_zone


def batch_step_zone(team, land, name: str) -> str:
    return (compile_folder_zone(name, lambda folder: land.fix_forward_owner(team, folder))
            or step_zone(name, land.is_test_step, lambda step: land.step_owner(team, step)) or "orc")
