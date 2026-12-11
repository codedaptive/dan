host: object  # set by bin/codeteam-question before this file runs: its globals, read at call time


def die(msg):
    print(f"codeteam-question: {msg}", file=host.sys.stderr)
    host.sys.exit(2)
