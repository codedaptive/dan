# Git says W is outside a work tree, asked first when W has no index or later when checkpoint gave no usable answer:
# `rev-parse --is-inside-work-tree` gave "false", or exited non-zero with "not a git repository" in stderr. Any
# other git failure is _Unusable.
class _OutsideGit(Exception):
    pass
