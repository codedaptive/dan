def log_lines(carry: bytes, data: bytes, *, final: bool) -> tuple[list[str], bytes]:
    buf = carry + data
    end = len(buf) if final else buf.rfind(b"\n") + 1
    return [line.decode(errors="replace") for line in buf[:end].splitlines()], buf[end:]
