# The words bash reads before a command without being the command: its reserved words that a command may follow
# (bash(1), SHELL GRAMMAR and Compound Commands), `time` (a reserved word in bash), and the `{` and `(` that open a
# group. A command after one of them in command position is the command that runs.
KEYWORDS = frozenset({"if", "then", "else", "elif", "do", "while", "until", "time", "!", "{", "("})
