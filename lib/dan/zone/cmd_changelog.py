"""zone-tool changelog: retired; prints that lanes write no changelog line."""


def cmd_changelog(args, *, ports):
    # Retired 2026-10-23, the user's ruling: lanes write no changelog lines. The guard (Kong)
    # writes one entry per feature when he clears it; the builder (Nagatha) puts the entries
    # into the logs before each promote. Kept so an old habit costs nothing: it writes nothing.
    print("zone-tool changelog is retired: lanes write no changelog line. Kong writes the "
          "feature's entry when he clears it. Nothing written.")
    return 0
