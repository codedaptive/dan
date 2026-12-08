"""narrow_folder: take a ccwuji folder's checkout back to its own paths, for codeteam_jj.narrow_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def narrow_folder(folder, *, config, run=None) -> tuple:
    """Run `ccwuji folder narrow <folder>` (actor codeteam-land), setting the folder's checkout back to the paths its
    record asks for (this drops what widen_for_run added), and return the checkout after it as ccwuji answers it in
    `paths`.

    A ccwuji refusal raises JjError with ccwuji's answer on `answer` (codeteam_ccwuji). Under history "jj" it raises
    JjError before any process starts."""
    if host.history() != "ccwuji":
        raise host.JjError("narrow_folder: only under history \"ccwuji\"")
    return tuple(host.codeteam_ccwuji(["folder", "narrow", str(folder)], folder, config=config, run=run)["paths"])
