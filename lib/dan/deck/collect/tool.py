import re

from .build_tools import BUILD_TOOLS
from .word import WORD

_WORK_TOOLS = ("ccjin", "ccwuji", "ccting", "cctao", "codeteam-land", "git", "pytest")
TOOL = re.compile("|".join(map(re.escape, BUILD_TOOLS)) + "|" + WORD.format("|".join(map(re.escape, _WORK_TOOLS))))
