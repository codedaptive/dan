"""One `ccjin run`, printed as zone-tool prints it (ccjin_run_printed)."""
from pathlib import Path
from typing import Callable

from zone_tool.ccjin_stop import ccjin_stop


def ccjin_run_printed(root: Path, words: list[str], call: Callable[[Path, list[str]], dict]) -> dict:
    """One `ccjin run <words>` through call(root, words): the command line printed before it, each check's answer
    and ccjin's next step after; ccjin's answer."""
    print("ccjin run " + " ".join(words), flush=True)
    answer = call(root, ["run", *words])
    ccjin_stop(answer)
    for c in answer.get("checks", []):
        how = (f"answered from receipt {c.get('receipt')}" if c.get("answered")
               else f"ran {c.get('ran_seconds')} s, receipt {c.get('receipt')}")
        print(f"{c['id']}  {c['kind']}  {c['verdict']}  {how}")
        for f in c.get("failures", []):
            print(f"    {f['name']}: {f['message']}")
        if c.get("reason"):
            print(f"    reason: {c['reason']}")
    print(f"next: {answer.get('next', '')}", flush=True)
    return answer
