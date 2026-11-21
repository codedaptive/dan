"""Team.render_roles, bound in the class body in team/team.py."""
from .load_v1 import v1


def render_roles(self):
    v1.render_roles(self.t, self.team_json())
    for f in (self.t.home / "roles").glob("*.md"):
        text = f.read_text()
        new = self.rewrite_role(text)
        if self.product != "codeteam" and "## Your work, and what is not yours" not in new:
            new = new.rstrip("\n") + self.HARNESS_RULE     # templates carry it since decision 101; backstop only
        if new != text:
            f.write_text(new)
