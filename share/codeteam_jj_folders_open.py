"""FoldersOpen: the error for a zone whose rewrite would move folders still open on it, for codeteam_jj.FoldersOpen."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


class FoldersOpen(host.JjError):
    def __init__(self, zone, folders):
        super().__init__(f"zone {zone} has folders open on the commits it would rewrite: {', '.join(folders)}; it waits until they have joined and zit has passed")
        self.folders = tuple(folders)
