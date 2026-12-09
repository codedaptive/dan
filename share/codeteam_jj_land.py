"""land: land a squash on integration with ccwuji, moving integration only if the merge is clean, for
codeteam_jj.land."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def land(repo, cwd, integration, squash, message, *, config=None, run=None) -> host.Landing:
    """Land the squash on integration and move integration only if clean (SPEC v5.5 §8.1, §14.2).

    `ccwuji land` lands the squash, given as a commit or as the ccwuji change ID (or a unique prefix of one) of a
    squash at refs/wuji/squash/* (_ccwuji_commit), on the integration branch ccwuji is configured with; repo,
    integration and message are not used. A clean land returns the receipt files ccwuji settled (its answer's
    `settled`, ccwuji 0.9.3; none on 0.9.1). A conflict lands nothing and returns the files ccwuji names."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not squash:
        raise ValueError("a squash revision is required")
    if not message:
        raise ValueError("a merge message is required")
    # ccwuji land takes only a full commit ID.
    commit = host._ccwuji_commit(cwd, squash, config, run)[1]
    try:
        answer = host.codeteam_ccwuji(["land", commit], cwd, config=config, run=run)
    except host.JjError as error:
        if error.answer is None or error.answer.get("outcome") != "conflict":
            raise
        return host.Landing(False, None, tuple(error.answer["files"]), ())
    # ccwuji names no paths a union step resolved, so resolved stays (); 0.9.1's answer has no `settled`.
    return host.Landing(True, answer["integration"], (), (), tuple(answer.get("settled", ())))
