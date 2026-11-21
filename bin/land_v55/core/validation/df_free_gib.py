# df_free_gib: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def df_free_gib(text: str) -> float | None:
    for line in text.splitlines()[1:]:
        columns = line.split()
        if len(columns) >= 6:
            try:
                return int(columns[3]) / (1024 * 1024)
            except ValueError:
                return None
    return None
