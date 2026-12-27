from os.path import basename

from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.setter_names import setter_names


def refuse_prompt_setting(prefix_value: str, words: list[str]) -> None:
    pairs = declared_pairs(words)
    values = [prefix_value]
    targets = []
    if pairs is not None:
        values.extend(value for name, _, value in pairs if name in ("PS4", "PS4+"))
    elif words:
        targets = setter_names(basename(words[0]), words[1:])
    if "PS4" in targets or any("$" in value or "`" in value for value in values):
        deny("bash expands PS4 before each traced command (set -x, bash -x) and runs any $( ) in it; "
             "even PS4='+ $LINENO: ' is refused; set PS4 to plain text")
