from pathlib import Path
from urllib.parse import unquote, urlsplit

from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.config_write import ConfigWrite
from dan.hooks.zone_guard.write_arguments import WriteArguments

_CURL_VALUES = {
    "--output": "o", "--output-dir": "dir", "--header": "H", "--user": "u", "--user-agent": "A",
    "--data": "d", "--data-binary": "d", "--data-raw": "d", "--request": "X", "--config": "K",
    "--cookie": "b", "--cookie-jar": "c", "--referer": "e", "--upload-file": "T", "--proxy": "x",
    "--write-out": "w", "--max-time": "m", "--retry": "retry", "--connect-timeout": "timeout", "--url": "url",
}
_CURL_FLAGS = {"--remote-name": "O", "--remote-name-all": "O", "--remote-header-name": "J"}
_WGET_VALUES = {
    "--output-document": "O", "--directory-prefix": "P", "--output-file": "o", "--append-output": "a",
    "--input-file": "i", "--user-agent": "U", "--header": "header", "--timeout": "T", "--tries": "t",
    "--level": "l", "--accept": "A", "--reject": "R", "--user": "user", "--password": "password", "--execute": "e",
}
_WGET_FLAGS = {"--recursive": "r", "--mirror": "m", "--force-directories": "x", "--content-disposition": "disposition"}


def _landing(folder, url, default):
    try:
        name = unquote(urlsplit(url).path.rpartition("/")[2]) or default
    except ValueError:
        return ConfigWrite(folder, tree=True)
    return ConfigWrite(str(Path(folder) / name)) if name else ConfigWrite(folder, tree=True)


def _remote(folders, parsed, tree, default):
    writes = []
    if tree or not parsed.operands:
        writes = [ConfigWrite(folder, tree=True) for folder in folders]
    urls = parsed.operands + parsed.values.get("url", [])
    return writes + [_landing(folder, url, default) for folder in folders for url in urls]


def _unread_config(cmd, parsed, letter):
    if letter in parsed.values:
        deny(f"{cmd} -{letter} `{parsed.values[letter][0]}`: its settings can name any output file, so the guard cannot "
             "rule out a global git config file; give the options on the command line")


def _curl(ctx, args, cwd):
    parsed = WriteArguments(args, "AbcCdDeEFHKmoPQrtTuUwxXyYz", _CURL_VALUES, _CURL_FLAGS)
    _unread_config("curl", parsed, "K")
    folders = parsed.values.get("dir", [])
    writes = [ConfigWrite(str(Path(folder) / ctx.expand(path)))
              for folder in folders or ["."] for path in parsed.values.get("o", [])]
    tree = "J" in parsed.flags
    if tree or "O" in parsed.flags:
        writes.extend(_remote(folders or [cwd or "."], parsed, tree, ""))
    return writes


def download_writes(ctx, cmd: str, args: list[str], cwd: str | None) -> list[ConfigWrite]:
    if cmd == "curl":
        return _curl(ctx, args, cwd)
    parsed = WriteArguments(args, "aABDeiIlOoPQRtTUXw", _WGET_VALUES, _WGET_FLAGS)
    _unread_config("wget", parsed, "e")
    if "O" in parsed.values:
        return [ConfigWrite(path) for path in parsed.values["O"]]
    return _remote(parsed.values.get("P", [cwd or "."]), parsed,
                   not parsed.flags.isdisjoint(_WGET_FLAGS.values()) or "i" in parsed.values, "index.html")
