"""A path resolved to the real name it holds; harness_guard/resolve.py gives it, folder_step.py, git_folder.py,
tar_targets.py and harness_guard/unknown.py read it."""
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout


class RealPath(str):
    """A path resolved to the real name it holds (harness_guard/resolve.py): a `$`, backtick or brace in it is a
    character of that name, one the shell took literally (quoted or escaped), not an expansion, so the guard knows
    the path whatever it holds. Text alone cannot say so: `/out/a{b,c}` is two folders written bare and one folder
    called that once resolved."""
