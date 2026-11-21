# slow_re: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Its own file though only slow_report uses it: slow_site and slow_new sit between them in load order.
SLOW_RE = re.compile(r"^(?P<path>[^:\s]+\.swift):(?P<line>\d+):(?P<col>\d+): warning: (?P<what>.+?) took (?P<ms>\d+)ms to type-check")
