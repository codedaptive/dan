STDIN_SHELL_REFUSAL = (
    "git config write outside the clone: a shell reading its commands from stdin runs what the guard cannot read "
    "(ruling R-1); run them from a script file: `sh script.sh` here, or `ssh host sh -s < script.sh` on another host"
)
