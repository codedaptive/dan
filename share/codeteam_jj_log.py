"""_log: `jj log` of a revset with a template, without the graph, for codeteam_jj._log."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _log(cwd, revset, template, config, run):
    return host._jj(["log", "--no-graph", "-r", revset, "-T", template], cwd, config, run).stdout
