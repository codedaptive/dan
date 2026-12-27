import re

from dan.hooks.words.deny import deny


def refuse_prompt_expansion(cmd: str) -> None:
    line = cmd.replace("\\\n", "")
    if "@P}" in line or re.search(r"\$\{(?:[^}]*|!?\w+\[.*?\])@[$`][^}]*\}", line, re.S):
        deny("the guard cannot tell what `${...@P}` runs, including an operator built from $ or a backtick: "
             "it expands a prompt string, which runs any $( ) in it; write the value with printf or a plain assignment")
