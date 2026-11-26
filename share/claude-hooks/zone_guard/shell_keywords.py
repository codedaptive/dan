# The words the shell (bash, and zsh, which the Bash tool runs) reads before a command without being the command:
# bash's reserved words that a command may follow (bash(1), SHELL GRAMMAR and Compound Commands), `time`, `coproc`
# (bash), and zsh's precommand modifiers `nocorrect` and `noglob`. A command after one of them in command position is
# the command that runs (strip_keywords drops all but noglob, which strip_prefix drops as a wrapper). `!`, `{` and
# `(` are not listed: segments() splits at them, so they never lead a segment.
KEYWORDS = frozenset({"if", "then", "else", "elif", "do", "while", "until", "time", "coproc", "nocorrect", "noglob"})
