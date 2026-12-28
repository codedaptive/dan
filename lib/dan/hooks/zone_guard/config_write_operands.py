from pathlib import Path

from dan.hooks.words.tar_targets import tar_targets
from dan.hooks.zone_guard.compression_writes import compression_writes
from dan.hooks.zone_guard.config_write import ConfigWrite
from dan.hooks.zone_guard.download_writes import download_writes
from dan.hooks.zone_guard.path_args import path_args
from dan.hooks.zone_guard.run_option_values import run_option_values
from dan.hooks.zone_guard.write_arguments import WriteArguments

_INPUT_OPTIONS = {
    "touch": ("Adrt", {"--date": "d", "--reference": "r"}),
    "truncate": ("rs", {"--reference": "r", "--size": "s"}),
}
_SPLIT_VALUES = {
    "--suffix-length": "a", "--bytes": "b", "--line-bytes": "C", "--lines": "l", "--number": "n",
    "--separator": "t", "--additional-suffix": "extra", "--filter": "filter",
}
_PATCH_VALUES = {
    "--prefix": "B", "--ifdef": "D", "--directory": "d", "--fuzz": "F", "--get": "g", "--input": "i",
    "--output": "o", "--strip": "p", "--reject-file": "r", "--version-control": "V", "--debug": "x",
    "--basename-prefix": "Y", "--suffix": "z", "--quoting-style": "quoting",
}


def _split(args):
    parsed = WriteArguments(args, "abClnpt", _SPLIT_VALUES)
    try:
        length = int(parsed.values.get("a", ["2"])[-1])
    except ValueError:
        length = None
    extra = parsed.values.get("extra", [""])[-1].casefold()
    return [ConfigWrite(prefix, suffix=(length, extra)) for prefix in parsed.operands[1:2]]


def _patch(ctx, args, cwd):
    parsed = WriteArguments(args, "BDdFgioprVxYz", _PATCH_VALUES)
    outputs = parsed.values.get("o", [])
    if dirs := parsed.values.get("d"):
        folder = Path(*map(ctx.expand, dirs))
        writes = [ConfigWrite(str(folder / ctx.expand(path))) for path in parsed.operands + outputs]
        return [ConfigWrite(str(folder), tree=True), *writes]
    writes = [ConfigWrite(path) for path in path_args(args) + outputs]
    if not parsed.operands:
        writes.append(ConfigWrite(cwd or ".", tree=True))
    return writes


def config_write_operands(ctx, cmd: str, args: list[str], cwd: str | None) -> list[ConfigWrite]:
    if cmd in _INPUT_OPTIONS:
        return [ConfigWrite(path) for path in WriteArguments(args, *_INPUT_OPTIONS[cmd]).operands]
    if cmd in ("split", "gsplit"):
        return _split(args)
    if cmd == "patch":
        return _patch(ctx, args, cwd)
    if cmd in ("curl", "wget"):
        return download_writes(ctx, cmd, args, cwd)
    if cmd in ("gzip", "gunzip", "bzip2", "bunzip2", "xz", "unxz", "zstd", "unzstd",
               "lzma", "unlzma", "lz4", "unlz4", "pigz", "unpigz"):
        return compression_writes(ctx, cmd, args, cwd)
    if cmd == "unzip":
        folders = run_option_values(args, ("d", (), "P", "", ())) or [cwd or "."]
    else:
        folders = tar_targets([cmd, *args], cwd or ".", lambda path, base: str(Path(base) / ctx.expand(path)))
    return [ConfigWrite(folder, tree=True) for folder in folders]
