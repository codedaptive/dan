"""_probe_unit_run: the nodeids a unit run would run, asked of pytest itself, for codeteam_kinds_pytest._probe_unit_run."""

host: object  # a live view of share/codeteam_kinds_pytest.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_kinds_pytest's behalf


def _probe_unit_run(config: host.pytest.Config) -> set[str]:
    env = dict(host.os.environ, CODETEAM_TEST_GROUP="unit", GROUP="unit")
    with host.tempfile.TemporaryDirectory(prefix="codeteam-kinds-") as folder:
        probe_file = host.Path(folder) / "unit-nodeids.json"
        command = [host.sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "-p", host.PLUGIN,
                   f"{host.PROBE_OPTION}={probe_file}", *_probe_args(config.invocation_params.args)]
        result = host.subprocess.run(command, cwd=config.invocation_params.dir, env=env, capture_output=True, text=True)
        if not probe_file.exists():
            tail = "\n".join((result.stdout + result.stderr).splitlines()[-host.PROBE_OUTPUT_LINES:])
            raise host.pytest.UsageError(f"codeteam kinds: the unit probe wrote no nodeids (exit {result.returncode}); "
                                         f"no kind can be selected. Its last output:\n{tail}")
        return set(host.json.loads(probe_file.read_text()))


def _probe_args(args: tuple[str, ...]) -> list[str]:
    """The run's own arguments without this plugin's options and without the -p pairs the probe adds itself."""
    kept: list[str] = []
    skip_next = False
    for index, arg in enumerate(args):
        if skip_next:
            skip_next = False
            continue
        if arg.startswith((f"{host.KIND_OPTION}=", f"{host.PROBE_OPTION}=")):
            continue
        if arg in (host.KIND_OPTION, host.PROBE_OPTION) or (
                arg == "-p" and index + 1 < len(args) and args[index + 1] in ("no:cacheprovider", host.PLUGIN)):
            skip_next = True
            continue
        kept.append(arg)
    return kept
