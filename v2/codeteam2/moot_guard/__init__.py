"""The loop's questions to moot before and after an idle session is cleared: is moot there, and did the handoff land."""
# The submodules bind the moot_call module (as _moot) first; the last import then makes the package name the function.
from .handoff_read_back import handoff_read_back
from .moot_answers import moot_answers
from .moot_call import moot_call

__all__ = ["handoff_read_back", "moot_answers", "moot_call"]
