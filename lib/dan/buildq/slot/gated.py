from collections.abc import Collection

from dan.buildq.slot.asks_info import asks_info
from dan.buildq.slot.before_separator import before_separator
from dan.buildq.slot.gated_verbs import GATED
from dan.buildq.slot.subcommand import subcommand

_XCODEBUILD_INFO = {"-list", "-version", "-showsdks", "-showBuildSettings", "-showdestinations", "-showTestPlans",
                    "-resolvePackageDependencies", "-help", "-usage", "-license", "-checkFirstLaunchStatus",
                    "-runFirstLaunch", "-find-executable", "-find-library", "-showBuildTimingSummary"}
_INFO_FLAGS = {"--version", "-V", "--help"}


def gated(name: str, args: list[str], levels: Collection[str] | None = None) -> bool:
    if name == "xcodebuild":
        return _XCODEBUILD_INFO.isdisjoint(args)
    if name in ("cargo", "cctao") and not _INFO_FLAGS.isdisjoint(before_separator(args)):
        return False
    verb = subcommand(name, args)
    if verb not in GATED.get(name, set()):
        return False
    return name != "ccjin" or _ccjin_gated(verb, args, levels)


def _ccjin_gated(verb: str, args: list[str], levels: Collection[str] | None) -> bool:
    if asks_info(verb, args):
        return False
    if verb != "prove":
        return True
    if asks_info(verb, args, {"--plan"}):
        return False
    named = _levels(before_separator(args))
    return not levels or not named or any(level in levels for level in named)


def _levels(flags: list[str]) -> list[str]:
    named = []
    for i, a in enumerate(flags):
        if a.startswith("--level="):
            named.append(a[len("--level="):])
        elif a == "--level" and i + 1 < len(flags):
            named.append(flags[i + 1])
    return named
