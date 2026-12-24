from dan.paths.env_name import env_name

SESSION_PREFIX = env_name("CODETEAM_HOME").removesuffix("HOME")
