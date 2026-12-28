import json
import subprocess
import sys
import tempfile
from pathlib import Path


def _run(ccwko: str, argv: list[str], store: str) -> tuple[int, object]:
    done = subprocess.run([ccwko, *argv, "--store", store, "--json"], capture_output=True, text=True)
    try:
        return done.returncode, json.loads(done.stdout)
    except json.JSONDecodeError:
        return done.returncode, {"unparsed": done.stdout}


def _write(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def run_steps(ccwko: str, fixture: Path, client_revision: str, out: Path) -> None:
    spec = json.loads(fixture.read_text(encoding="utf-8"))
    folder = str(fixture.resolve().parent)
    store = tempfile.mkdtemp(prefix="ccwko-trial-")
    steps = []
    for step in spec["steps"]:
        code, answer = _run(ccwko, [word.replace("{dir}", folder) for word in step["argv"]], store)
        steps.append({"name": step["name"], "exit": code, "answer": answer})
    _write(out, {"client": "dan2x", "client_revision": client_revision, "fixture": spec["name"], "steps": steps})


def _evaluate_argv(step: dict, index: int, case: dict, scratch: Path) -> list[str]:
    policy = scratch / f"policy-{index:02d}.json"
    _write(policy, step.get("policy", case["policy"]))
    argv = ["evaluate", "--transition", step["transition"], "--parent", step["parent"],
            "--revision", step["revision"]]
    for name, revision in step.get("revision_of", {}).items():
        argv += ["--revision-of", f"{name}={revision}"]
    argv += ["--scope", step["scope"], "--policy", str(policy)]
    if "order" in step:
        return argv + ["--order", step["order"]]
    results = scratch / f"results-{index:02d}.json"
    _write(results, case["results"] + step.get("results", []))
    return argv + ["--results", str(results)]


def _order_argv(step: dict) -> list[str]:
    argv = [step["operation"], step["id"]]
    for key, value in step.items():
        if key in ("operation", "id"):
            continue
        if key == "removal":
            argv += ["--removed"] if value == "removed" else ["--kept", value]
            continue
        for item in value if isinstance(value, list) else [value]:
            argv += [f"--{key.replace('_', '-')}", item]
    return argv


def _read(value: object, *path: str | int) -> object:
    try:
        for key in path:
            value = value[key]
    except (KeyError, IndexError, TypeError):
        return None
    return value


def _view(out: object, expected: dict) -> dict:
    history = _read(out, "record", "history")
    reason = _read(out, "reason")
    text = expected.get("reason_contains")
    views = {
        "ok": _read(out, "ok"),
        "rule": _read(out, "rule"),
        "reason_contains": text if isinstance(reason, str) and text is not None and text in reason else reason,
        "state": _read(out, "record", "state"),
        "history_entries": len(history) if isinstance(history, list) else None,
        "removal": _read(history, -1, "event", "step", "close", "removal"),
    }
    return {key: views.get(key) for key in expected if key != "exit_code"}


def run_case(ccwko: str, path: Path, client_revision: str, out_dir: Path) -> None:
    case = json.loads(path.read_text(encoding="utf-8"))
    store = tempfile.mkdtemp(prefix="ccwko-trial-")
    scratch = Path(tempfile.mkdtemp(prefix="ccwko-trial-files-"))
    fixture, reference, ours = [], [], []
    for index, (step, expected) in enumerate(zip(case["request"], case["expected"], strict=True)):
        operation = step["operation"]
        name = f"{index:02d}-{operation}"
        argv = _evaluate_argv(step, index, case, scratch) if operation == "evaluate" else _order_argv(step)
        code, raw = _run(ccwko, argv, store)
        rest = {key: value for key, value in expected.items() if key != "exit_code"}
        if "answer" in expected or _read(raw, "unparsed") is not None:
            answer = raw
        else:
            answer = _view(raw, expected)
        fixture.append({"name": name, "expect_exit": expected["exit_code"]})
        reference.append({"name": name, "exit": expected["exit_code"], "answer": expected.get("answer", rest)})
        ours.append({"name": name, "exit": code, "answer": answer, "raw": raw})
    title = case["name"]
    _write(out_dir / f"{title}.fixture.json", {"name": title, "steps": fixture})
    _write(out_dir / f"{title}.reference.json", {"client": "reference", "fixture": title, "steps": reference})
    _write(out_dir / f"{title}.dan2x.json",
           {"client": "dan2x", "client_revision": client_revision, "fixture": title, "steps": ours})


def main(argv: list[str]) -> int:
    match argv:
        case ["steps", ccwko, fixture, client_revision, out]:
            run_steps(ccwko, Path(fixture), client_revision, Path(out))
        case ["cases", ccwko, client_revision, out_dir, *cases] if cases:
            Path(out_dir).mkdir(parents=True, exist_ok=True)
            for path in cases:
                run_case(ccwko, Path(path), client_revision, Path(out_dir))
        case _:
            print("usage: steps <ccwko> <fixture.json> <client_revision> <out.json> | "
                  "cases <ccwko> <client_revision> <out_dir> <case.json>...", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
