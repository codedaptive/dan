def runs_under(read_table, pid: int, ancestor: object) -> bool:
    if type(ancestor) is not int or ancestor <= 0:
        return False
    table = read_table()
    seen = set()
    while pid > 0 and pid not in seen:
        if pid == ancestor:
            return True
        seen.add(pid)
        pid = table.get(pid, (0, 0.0))[0]
    return False
