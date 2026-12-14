from dan.hooks.zone_guard.configured_remote_move import configured_remote_move
from dan.hooks.zone_guard.zone_ref import zone_ref
from dan.hooks.zone_guard.zone_ref_words import zone_ref_words

# Each command's short options that take a value, its long options (`git push -h`, `git fetch -h`, `git pull -h`,
# `git send-pack -h`, git 2.56) for long_option's abbreviations, and the long ones that take the next word as their
# value. Skipping the values keeps the remote the first name: pull's merge options -s, -X and its -o take one.
_OPTIONS = {
    "push": ("o", """
        verbose quiet repo all branches mirror delete tags dry-run porcelain force force-with-lease force-if-includes
        recurse-submodules thin receive-pack exec set-upstream progress prune no-verify verify follow-tags signed
        atomic push-option ipv4 ipv6""",
             "repo recurse-submodules receive-pack exec push-option"),
    "send-pack": ("", """
        verbose quiet receive-pack exec remote all dry-run mirror force signed push-option progress thin atomic
        stateless-rpc stdin helper-status force-with-lease force-if-includes""",
                  "receive-pack exec remote push-option"),
    "fetch": ("jo", """
        verbose quiet all set-upstream append atomic upload-pack force multiple tags jobs prefetch prune prune-tags
        recurse-submodules dry-run porcelain write-fetch-head keep update-head-ok progress depth shallow-since
        shallow-exclude deepen unshallow refetch update-shallow refmap server-option ipv4 ipv6 negotiation-restrict
        negotiation-tip negotiation-include negotiate-only filter auto-maintenance auto-gc show-forced-updates
        write-commit-graph stdin""",
              """upload-pack jobs depth shallow-since shallow-exclude deepen refmap server-option negotiation-restrict
        negotiation-tip negotiation-include filter"""),
    "pull": ("sXo", """
        verbose quiet progress recurse-submodules rebase stat compact-summary log signoff squash commit edit cleanup
        ff ff-only verify verify-signatures autostash strategy strategy-option gpg-sign allow-unrelated-histories all
        append upload-pack force tags prune jobs dry-run keep depth shallow-since shallow-exclude deepen unshallow
        update-shallow refmap server-option ipv4 ipv6 negotiation-restrict negotiation-tip negotiation-include
        show-forced-updates set-upstream""",
             """cleanup strategy strategy-option upload-pack depth shallow-since shallow-exclude deepen refmap
        server-option negotiation-restrict negotiation-tip negotiation-include"""),
}
# The push options that push every branch, zone/* among them, whatever the command names.
_EVERY_BRANCH = ("--all", "--branches", "--mirror")


def _pushed(ctx, sub, given, names, where):
    """The zone ref a push or send-pack (`sub`) with the options `given` and the other words `names` would write."""
    every = next((option for option in _EVERY_BRANCH if option in given), None)
    if every:
        return every
    names = names if "--repo" in given else names[1:]
    if names:
        return next((name for name in names if zone_ref(name)), None)
    if sub == "send-pack":
        return "no ref (it updates every branch both sides have)"
    return configured_remote_move(ctx, "push", *where)


def _fetched(ctx, opts, names, where):
    """The zone ref a fetch or pull with the options `opts` and the refspecs `names` would write."""
    named = next((name for name in names if (":" in name or "$" in name or "`" in name) and zone_ref(name)), None)
    refmap = next((f"--refmap={value}" for option, value in opts if option == "--refmap" and value and zone_ref(value)),
                  None)
    return named or refmap or configured_remote_move(ctx, "fetch", *where)


def zone_ref_remote(ctx, sub, rest, where):
    """The first zone ref (zone_ref) that `git push`, `git send-pack`, `git fetch` or `git pull` (`sub`, pull judged
    as the fetch it runs) with the words `rest` would write, else None; `where` is (folder, the git command's words
    after `git`, its VAR=value prefix, the -c and --config-env options its alias expansions carried), from which
    configured_remote_move reads the config the command reads.

    The first name is the remote (send-pack's: a git folder or URL), unless push's --repo (or --repo=) gives it: then
    every name is a refspec. A push or send-pack writes each refspec's destination (the word itself when it has no
    `:`), and with --delete or -d deletes each name, the same words; --all, --branches and --mirror push every branch,
    and are returned as the word; a push naming no refspec writes what its config says (remote.<name>.push,
    remote.<name>.mirror, push.default matching), and a send-pack naming no ref updates every branch both sides have.
    A fetch or pull writes a refspec with a `:` destination (`git fetch origin zone/x` only reads zone/x), or a word
    holding `$` or a backtick, which may expand to one, each --refmap value's destination, and beside them every
    remote.<name>.fetch destination it reads (git updates the remote-tracking refs those map, refspecs named or not).
    fetch --stdin and send-pack --stdin are returned as `--stdin`: their refspecs come from where the hook cannot
    see them."""
    opts, names = zone_ref_words(rest, *_OPTIONS[sub])
    given = [option for option, _ in opts]
    if "--stdin" in given:
        return "--stdin"
    if sub in ("push", "send-pack"):
        return _pushed(ctx, sub, given, names, where)
    return _fetched(ctx, opts, names[1:], where)
