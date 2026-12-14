def handed_prefix(own):
    """The part of strip_prefix's reading `own` of a segment that the commands it runs keep as their prefix (under
    an env -C or sudo -D, or in a line it runs: env -S, sudo/doas -s, sudo -i, a shell's -c, a runner, eval): the
    VAR=value pairs in front of them (`GIT_DIR=x env -C d git commit` runs git with GIT_DIR set) and the wrapper option
    skip_wrapper_options could not read (" unknown option"), without the folder and command-line keys (" cwd",
    " split", " shell"). check_command gives it to those commands' check_tool, under each one's own prefix, which
    wins."""
    return {k: v for k, v in own.items() if not k.startswith(" ") or k == " unknown option"}
