host: object  # set by bin/codeteam-check-team before this file runs: its globals, read at call time


def say(ok, what, hint=""):
    tag = {True: "PASS", False: "FIX ", None: "INFO"}[ok]
    if ok is False:
        host.bad += 1  # the tool's count of FIX lines, which sets its exit code
    print(f"  {tag} {what}" + (f"  -> {hint}" if hint and ok is not True else ""))
