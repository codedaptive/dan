def as_file(word):
    """`word` as a path check_write judges: "./" + word when it starts with "-" (a bare "-" included), else word.
    check_write skips a word starting with "-" as an option, so a word known to be a file (after "--", or an
    option's value, which getopt takes even when it starts with "-") is given "./" first."""
    return f"./{word}" if word.startswith("-") else word
