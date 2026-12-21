from dan.model.errors import JjError


def push_off(self, cwd) -> bool:
    try:
        return (self.git.config(cwd, "codeteam.publishPush") or "").strip() == "false"
    except JjError:
        return False
