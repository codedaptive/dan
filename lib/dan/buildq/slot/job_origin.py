from dan.paths.env_name import env_name


def job_origin(env) -> dict:
    session = env.get(env_name("CODETEAM_SESSION")) or None
    return {"source": env.get(env_name("CODETEAM_JOB_SOURCE")) or ("manual" if session else None),
            "zone": env.get(env_name("CODETEAM_JOB_ZONE")) or None,
            "session": session}
