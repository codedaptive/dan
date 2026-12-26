from dan.buildq.job_uses_jin import job_uses_jin


def team_uses_jin(ports) -> bool:
    return job_uses_jin(ports, {"env": ports.env})
