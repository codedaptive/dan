"""Runtime.reload: the manifest read again when it changes."""
import os


def manifest_mtime(self):
    try:
        return os.path.getmtime(self.team.manifest)
    except (OSError, AttributeError, TypeError):
        return None


def reload(self):
    try:
        new = type(self.team)(self.team.manifest)
        new.render_roles()
    except (Exception, SystemExit) as e:   # a half-saved or (to this loop's code) invalid manifest: keep
        # the old one. SystemExit too: v1's Team exits on a bad manifest, and that stopped moot's loop
        # (2026-10-27: a manifest only newer code accepts). Restarting the loop loads newer code.
        self.log(f"manifest changed but could not be read ({type(e).__name__}: {e}); keeping the previous one "
                 f"(if codeteam itself changed, restart the loop: Ctrl-C in its pane, then codeteam2 ensure-loop)")
        return
    self.team = new
    self.log("manifest changed: read again, role files re-rendered; sessions started from now on use it")
