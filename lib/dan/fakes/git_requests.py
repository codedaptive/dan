"""List a revision range's commits, oldest first, with the request names each one's trailers carry."""


def commit_requests(git, repo, revisions):
    tips, excludes = sides = [], []
    negated = False
    for revision in revisions:
        if revision == "--not":
            negated = not negated
        elif ".." in revision:
            base, tip = revision.split("..", 1)
            sides[negated].append(tip)
            sides[not negated].append(base)
        else:
            sides[negated != revision.startswith("^")].append(revision.removeprefix("^"))
    return [(commit.oid, [value.strip() for key, _, value in (line.partition(":") for line in commit.trailers)
                          if key.lower() == "wuji-request" and value.strip()])
            for commit in git.log(repo, tuple(tips), exclude=tuple(excludes), reverse=True)]
