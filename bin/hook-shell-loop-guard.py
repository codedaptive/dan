#!/usr/bin/env python3
import sys

sys.dont_write_bytecode = True


def _record_fault(error: ImportError) -> None:
    try:
        from dan.failures.append_fault import append_fault
        from dan.model.dan_version import dan_version
        from dan.paths.fault_log import fault_log_path
        from dan.program.hooks import session
        ctx = session()
        append_fault(ctx.ports.files, ctx.ports.clock, fault_log_path(ctx.HOME), tool="hooks", version=dan_version(),
                     reason=str(error), folder=str(ctx.cwd), minutes_lost=0, lock_bound=0)
    except Exception as failure:
        print(f"The fault line was not written: {failure}", file=sys.stderr)


if __name__ == "__main__":
    codex_dispatch = globals().get("_codex_dispatch")
    try:
        from dan.hooks.shell_loop_guard.main import decide
        out = decide(sys.stdin.read(), report_parser_failure=_record_fault if codex_dispatch else None)
        if out:
            print(out)
    except ImportError:
        if codex_dispatch:
            raise
    except Exception:
        pass
