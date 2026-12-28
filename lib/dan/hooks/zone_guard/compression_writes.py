from pathlib import Path

from dan.hooks.zone_guard.config_write import ConfigWrite
from dan.hooks.zone_guard.spread_words import spread_words
from dan.hooks.zone_guard.write_arguments import WriteArguments

_FLAGS = {"--decompress": "d", "--uncompress": "d", "--stdout": "c", "--to-stdout": "c", "--keep": "k"}
_SUFFIXES = (".gz", ".z", "-gz", ".zz", ".bz2", ".bz", ".xz", ".lzma", ".lz4", ".zst")
_TAR = (".tgz", ".tbz2", ".txz", ".tzst")


def _output(path, custom):
    if custom and path.endswith(custom):
        return path.removesuffix(custom)
    folded = path.casefold()
    for suffix in _TAR:
        if folded.endswith(suffix):
            return str(Path(path).with_suffix(".tar"))
    for suffix in _SUFFIXES:
        if folded.endswith(suffix):
            return path[:-len(suffix)]
    return path.removesuffix(Path(path).suffix)


def compression_writes(ctx, cmd: str, args: list[str], cwd: str | None) -> list[ConfigWrite]:
    parsed = WriteArguments(args, "SoDT" if cmd in ("zstd", "unzstd") else "S", {"--suffix": "S"}, _FLAGS)
    if "c" in parsed.flags:
        return []
    decompressor = cmd in ("gunzip", "bunzip2", "unxz", "unzstd", "unlzma", "unlz4", "unpigz")
    writes = []
    if not decompressor and "k" not in parsed.flags:
        writes = [ConfigWrite(path, deleting=True) for path in parsed.operands]
    if "o" in parsed.values:
        return writes + list(map(ConfigWrite, parsed.values["o"]))
    if decompressor or "d" in parsed.flags:
        custom = parsed.values.get("S", [""])[-1]
        writes.extend(ConfigWrite(_output(path, custom)) for path in spread_words(ctx, parsed.operands, cwd))
    return writes
