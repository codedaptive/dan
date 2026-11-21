from buildq.runner.output import output


def ps_command(pid: int) -> str:
    return output("ps", "-ww", "-o", "command=", "-p", str(pid)).strip()
