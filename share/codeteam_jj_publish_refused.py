"""PublishRefused: the error for a base that is no longer where publish expected it, for codeteam_jj.PublishRefused."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


class PublishRefused(host.JjError):
    def __init__(self, base, expected, position):
        super().__init__(f"base {base} is at {position}, not {expected}; nothing moved")
        self.base = base
        self.expected = expected
        self.position = position
