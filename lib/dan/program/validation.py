"""Probe capacity on a validation machine without Dan installed."""
# Appended to the capacity probe on the validation machine, which need not have Dan installed.
CAPACITY_DRIVER = (
    "\nimport sys, subprocess, functools, types\n"
    "proc = types.SimpleNamespace(run=functools.partial(subprocess.run, capture_output=True, text=True))\n"
    "print(disk_free_gib(sys.argv[1], proc=proc))\n"
)
