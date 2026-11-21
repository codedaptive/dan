host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def tmux_server():
    sock = host.os.environ.get("CT_TMUX_SOCKET", "codeteam")
    return ["-L", sock] if sock else []
