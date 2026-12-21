def parent_walk(parents: dict[int, int], pid: int) -> list[int]:
    out, seen = [], {pid}
    while parents.get(pid, 0) > 0 and parents[pid] not in seen:
        pid = parents[pid]
        seen.add(pid)
        out.append(pid)
    return out
