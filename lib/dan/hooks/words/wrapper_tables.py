# The options of each wrapper strip_prefix looks past (env aside: env_option reads its own), as wrapper_options reads
# them: (the letters that take an attached value or the next word, the optional ones, the long options with the
# letter each reads as, the flag letters). From coreutils' nice, timeout, stdbuf and nohup, GNU time and macOS time
# (-l, -h), the macOS man pages of caffeinate and the shell's exec, and command (-p; -v and -V are read before this
# table), chronic (-e, -v) and unbuffer (-p), which take flags only.
# A letter not listed as valued is a flag, so a wrapper's value is never read as the command it runs; a letter the
# table does not name is refused in a lane session (skip_wrapper_options, check_tool).
_TIMEOUT = ("ks", "", {"--kill-after": "k", "--signal": "s", "--foreground": "f", "--preserve-status": "p",
                       "--verbose": "v", "--help": "h", "--version": "V"}, "")
_VERSION = {"--help": "h", "--version": "V"}
WRAPPER_TABLES = {
    "nice": ("n", "", {"--adjustment": "n", **_VERSION}, ""),
    "timeout": _TIMEOUT,
    "gtimeout": _TIMEOUT,
    "time": ("fo", "", {"--format": "f", "--output": "o", "--append": "a", "--portability": "p", "--verbose": "v",
                        "--quiet": "q", **_VERSION}, "apqvVlh"),
    "stdbuf": ("ioe", "", {"--input": "i", "--output": "o", "--error": "e", **_VERSION}, ""),
    "caffeinate": ("tw", "", {}, "dimsu"),
    "exec": ("a", "", {}, "cl"),
    "nohup": ("", "", _VERSION, ""),
    "command": ("", "", {}, "p"),
    "chronic": ("", "", {}, "ev"),
    "unbuffer": ("", "", {}, "p"),
}
