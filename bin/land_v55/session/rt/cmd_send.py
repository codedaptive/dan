host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def cmd_send(args):
    inbox, outbox, done = host.mail_dirs(args.mail)
    for d in (inbox, outbox, done):
        d.mkdir(parents=True, exist_ok=True)
    name = args.name if args.name.endswith(".md") else args.name + ".md"
    text = host.sys.stdin.read() if args.text == "-" else args.text
    (inbox / name).write_text(text.rstrip("\n") + "\n")
    print(inbox / name)
    return 0
