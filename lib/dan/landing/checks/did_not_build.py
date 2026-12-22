import re


def did_not_build(*texts: str) -> list[str]:
    crates = re.compile(r"could not compile `([^`\r\n]+)`")
    return list(dict.fromkeys(name for text in texts for name in crates.findall(text)))
