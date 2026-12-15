from __future__ import annotations

from pathlib import Path

from .resources import Resources


class RtMail(Resources):
    def cmd_send(self, args):
        inbox, outbox, done = self.mail_dirs(args.mail)
        for d in (inbox, outbox, done):
            self.ports.files.ensure_folder(d)
        name = args.name if args.name.endswith(".md") else args.name + ".md"
        text = self.ports.read_input() if args.text == "-" else args.text
        self.ports.files.write_text(inbox / name, text.rstrip("\n") + "\n")
        print(inbox / name, file=self.ports.stdout())
        return 0

    def cmd_watch(self, args):
        """Background watcher: exits when an inbox message has no reply, or at the timeout."""
        mail = self.ports.files.resolve(Path(args.inbox)).parent
        end = self.now() + args.timeout
        while True:
            waiting = self.unanswered(mail)
            if waiting:
                print("messages: " + ", ".join(waiting), file=self.ports.stdout())
                return 0
            if self.now() >= end:
                print("timeout: no messages", file=self.ports.stdout())
                return 0
            self.ports.clock.sleep(min(args.interval, max(0.0, end - self.now())))

    def last_activity(self, entry):
        _, _, done = self.mail_dirs(entry["mail"])
        times = [entry.get("launched_at", 0), entry.get("activity_floor", 0)]
        if self.ports.files.is_dir(done):
            times += [
                self.ports.files.info(f).mtime
                for f in self.ports.files.glob(done, "*.md")
                if not f.name.startswith(self.IDLE_CHECK)
            ]
        return max(times)

    @staticmethod
    def mail_dirs(mail):
        m = Path(mail)
        return m / "inbox", m / "outbox", m / "done"

    def unanswered(self, mail):
        inbox, outbox, _ = self.mail_dirs(mail)
        if not self.ports.files.is_dir(inbox):
            return []
        return sorted(
            f.name for f in self.ports.files.glob(inbox, "*.md") if not self.ports.files.exists(outbox / f.name)
        )
