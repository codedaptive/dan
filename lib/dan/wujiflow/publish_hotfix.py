from dan.model.errors import JjError, PublishRefused

from .push_off import push_off


def publish_hotfix(self, cwd, base, commit, expected, *, actor) -> str:
    """Publish a hotfix from the expected base and return its commit (SPEC v5.5 §22 step 4)."""
    if not base:
        raise ValueError("a base revision is required")
    if not commit:
        raise ValueError("a hotfix commit is required")
    if not expected:
        raise ValueError("an expected base commit is required")
    position = self.git.revision(cwd, base)
    if position != expected:
        raise PublishRefused(base, expected, position)
    target = self.git.revision(cwd, commit)
    try:
        self.wuji.publish_hotfix(cwd, target, actor=actor, push=not push_off(self, cwd))
    except JjError as error:
        if isinstance(error.answer, dict) and error.answer.get("outcome") == "origin-moved":
            raise PublishRefused(base, expected, self.git.revision(cwd, base)) from error
        raise
    position = self.git.revision(cwd, base)
    if position != target:
        raise PublishRefused(base, expected, position)
    return target
