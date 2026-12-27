import re

from dan.hooks.words.deny import deny


def refuse_prompt_expansion(cmd: str) -> None:
    if re.search(r"\$\{[^}]*@P\}", cmd.replace("\\\n", "")):
        deny("the guard cannot tell what `${...@P}` runs: it expands a prompt string, "
             "which runs any $( ) in it; write the value with printf or a plain assignment")
