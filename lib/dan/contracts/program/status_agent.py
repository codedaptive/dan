import os
import sys
import termios
import tty


def report(state, kind=None):
    fields = [f"state={state}"]
    if kind:
        fields.append(f"kind={kind}")
    fields.append("app=dan-test")
    print("\x1b]7501;" + ":".join(fields) + "\x1b\\", end="", flush=True)


def main():
    print("ready", os.environ.get("DAN_CONTRACT", ""), flush=True)
    fd = sys.stdin.fileno()
    previous = termios.tcgetattr(fd)
    tty.setcbreak(fd)
    line = ""
    try:
        while True:
            char = os.read(fd, 1).decode()
            if not char:
                return
            if char == "\x1b":
                line = ""
                report("idle")
            elif char in "\r\n":
                print(line, flush=True)
                words = line.split()
                line = ""
                if not words:
                    continue
                if words[0] == "exit":
                    sys.exit(int(words[1]))
                if words[0] == "blocked":
                    report("blocked", words[1])
                elif words[0] in ("idle", "working", "done", "error"):
                    report(words[0])
            else:
                line += char
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, previous)


if __name__ == "__main__":
    main()
