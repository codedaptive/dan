import os
from collections.abc import Mapping
from itertools import pairwise

from dan.hooks.words.cargo_subcommand import cargo_subcommand
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.cargo_alias import cargo_alias
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites

_NO_VALUE = {
    "--dry-run", "--workspace", "--all", "--allow-dirty", "--no-verify", "--locked", "--offline", "--frozen",
    "--all-features", "--no-default-features", "--keep-going", "-v", "-vv", "--verbose", "-q", "--quiet",
}


def cargo_publish_refusal(ctx, words: list[str], cwd: str | None, envs: Mapping[str, str]) -> None:
    if os.path.basename(words[0]) != "cargo":
        return
    words = cargo_alias(ctx, words, cwd, envs)
    sub = cargo_subcommand(words[1:])
    if sub != "publish" and not shell_rewrites(sub):
        return
    for previous, word in pairwise(words):
        if word == "--dry-run" and (not previous.startswith("-") or "=" in previous or previous in _NO_VALUE):
            return
    deny(f"{PKG_ROUTE}`cargo publish` uploads a release; a lane may run only `cargo publish --dry-run`")
