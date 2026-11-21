"""Team.rewrite_role, bound in the class body in team/team.py."""


@classmethod
def rewrite_role(cls, text):
    for pat, rep in cls.REWRITES:
        text = pat.sub(lambda _m, r=rep: r, text)
    return text
