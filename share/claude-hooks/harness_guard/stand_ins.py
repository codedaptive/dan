# The characters the shell expands or reads as a pattern when they stand bare, each with the private-use character
# quoted_literal puts in its place where the shell takes it literally (quoted or escaped), so brace_words, shell_value,
# glob_matches and unknown() read it as plain text; literal_text turns them back.
STAND_INS = {c: chr(0xE000 + i) for i, c in enumerate("{},*?[]~$`")}
