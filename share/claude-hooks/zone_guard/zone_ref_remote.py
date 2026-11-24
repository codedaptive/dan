from zone_guard.zone_ref import zone_ref
from zone_guard.zone_ref_words import zone_ref_words

# Each command's short options that take a value, its long options (`git push -h`, `git fetch -h`, git 2.56) for
# long_option's abbreviations, and the long ones that take the next word as their value. Skipping the values keeps
# the remote the first name.
_OPTIONS = {
    "push": ("o", """
        verbose quiet repo all branches mirror delete tags dry-run porcelain force force-with-lease force-if-includes
        recurse-submodules thin receive-pack exec set-upstream progress prune no-verify verify follow-tags signed
        atomic push-option ipv4 ipv6""",
             "repo recurse-submodules receive-pack exec push-option"),
    "fetch": ("jo", """
        verbose quiet all set-upstream append atomic upload-pack force multiple tags jobs prefetch prune prune-tags
        recurse-submodules dry-run porcelain write-fetch-head keep update-head-ok progress depth shallow-since
        shallow-exclude deepen unshallow refetch update-shallow refmap server-option ipv4 ipv6 negotiation-restrict
        negotiation-tip negotiation-include negotiate-only filter auto-maintenance auto-gc show-forced-updates
        write-commit-graph stdin""",
              """upload-pack jobs depth shallow-since shallow-exclude deepen refmap server-option negotiation-restrict
        negotiation-tip negotiation-include filter"""),
}


def zone_ref_remote(sub, rest):
    """The first zone ref (zone_ref) that `git push` or `git fetch` (`sub`) with the words `rest` would write, else
    None. The first name is the remote. A push writes each refspec's destination (the word itself when it has no
    `:`), and with --delete or -d deletes each name, the same words; a fetch writes only a refspec with a `:`
    destination (`git fetch origin zone/x` only reads zone/x), or a word holding `$` or a backtick, which may expand
    to one; fetch --stdin is returned as `--stdin`."""
    opts, names = zone_ref_words(rest, *_OPTIONS[sub])
    if sub == "fetch" and ("--stdin", None) in opts:
        return "--stdin"   # its refspecs come from where the hook cannot see them
    names = names[1:]
    return next((name for name in names
                 if (sub == "push" or ":" in name or "$" in name or "`" in name) and zone_ref(name)), None)
