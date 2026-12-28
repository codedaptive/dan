import re

WRITE_CALLS = {
    "python": re.compile(
        r"\b(?:(?P<pair>shutil\.(?:copy\w*|move|unpack_archive)|os\.(?:rename|replace|link|symlink))|"
        r"shutil\.(?:rmtree|make_archive|chown)|os\.(?:remove|unlink|mkdir|makedirs|rmdir|removedirs|truncate|"
        r"chmod|chown|utime))\b"
    ),
    "path": re.compile(r"\.(?:write_text|write_bytes|unlink|rename|mkdir|rmdir|touch|chmod|symlink_to|hardlink_to)\s*\("),
    "os_flags": re.compile(r"\b(?:O_WRONLY|O_RDWR|O_CREAT|O_APPEND|O_TRUNC)\b"),
    "node": re.compile(
        r"\b(?:(?P<pair>rename|copyFile|cp|symlink|link)|writeFile|appendFile|createWriteStream|unlink|rm|rmdir|"
        r"mkdir|truncate|chmod)(?:Sync)?\b"
    ),
    "perl": re.compile(
        r"\b(?:(?P<pair>rename|symlink|link)|(?P<many>unlink)|(?P<mode>chmod)|mkdir|rmdir|truncate|utime)\b"
    ),
    "ruby": re.compile(
        r"\b(?:(?P<pair>File\.(?:rename|symlink|link)|IO\.copy_stream|"
        r"FileUtils\.(?:cp|cp_r|copy\w*|mv|move|ln|ln_s|ln_sf|link|symlink|install))|"
        r"(?P<many>File\.(?:delete|unlink))|(?P<mode>File(?:Utils)?\.chmod(?:_R)?)|File\.(?:write|binwrite|truncate)|"
        r"IO\.(?:write|binwrite)|FileUtils\.\w+|Dir\.(?:mkdir|rmdir))\b"
    ),
}
