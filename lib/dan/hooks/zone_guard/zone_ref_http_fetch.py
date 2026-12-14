from dan.hooks.zone_guard.shell_rewrites import shell_rewrites


def zone_ref_http_fetch(rest):
    """The word refused when `git http-fetch` with the words `rest` may write a ref, else None. Its -w names a file
    under refs/ that it writes the fetched commit into (`-w heads/zone/x` moves a zone ref), and --stdin reads its
    commits and those refs from where the hook cannot see them. http-fetch reads each option from the word's second
    character (`-wFILE` is -w too), so any word starting with `-w` counts, and a word the shell rewrites
    (shell_rewrites) may become one: each is refused whatever ref it names."""
    return next((word for word in rest if word.startswith("-w") or word == "--stdin" or shell_rewrites(word)), None)
