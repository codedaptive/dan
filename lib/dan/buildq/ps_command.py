def ps_command(proc, pid: int, *, missing="") -> str | None:
    result = proc.run(["ps", "-ww", "-o", "command=", "-p", str(pid)])
    return result.text().strip() if result.returncode == 0 else missing
