"""Team.render_roles, bound in the class body in team/team.py."""


def render_roles(self):
    self.ports.seats.render_roles(self.team_json())
    files = self.ports.files
    folder = self.home / "roles"
    try:
        names = files.list_folder(folder)
    except OSError:
        return
    for name in names:
        if not name.endswith(".md"):
            continue
        f = folder / name
        text = files.read_text(f)
        new = self.rewrite_role(text)
        if new != text:
            files.write_text(f, new)
