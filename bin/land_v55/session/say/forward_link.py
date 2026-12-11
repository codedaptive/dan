from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _peer_manifest(t, other):
    """The other team's manifest: a sibling manifest whose product is `other`, else the tool's teams/<other>.toml."""
    for m in sorted(t.manifest.parent.glob("*.toml")):
        if m == t.manifest:
            continue
        try:
            o = host.Team(m)
        except SystemExit:
            continue
        if o.product == other:
            return m
    fallback = host.TOOL_DIR / "teams" / f"{other}.toml"
    if fallback.exists():
        return fallback
    host.sys.exit(f"link:{other}: no manifest for team {other} beside {t.manifest} or in "
                  f"{host.TOOL_DIR / 'teams'}; nothing was sent")


def _codeteam2(other, argv):
    """Run codeteam2 with argv; exit naming the link when it fails."""
    # The other team's say must not judge this sender against this session.
    r = host.subprocess.run([str(host.TOOL_DIR / "v2" / "bin" / "codeteam2"), *argv], capture_output=True, text=True,
                            env={k: v for k, v in host.os.environ.items() if k != "CODETEAM_SESSION"})
    if r.returncode != 0:
        host.sys.exit(f"link:{other}: codeteam2 say failed: {(r.stderr or r.stdout).strip()}")
    return r.stdout


def forward_link(t, a, kind, text, channel_path: Path):
    """Send a link:<team> message from cmd_say's args `a` to the other team and print what was posted."""
    other = a.channel[5:]
    if other not in t.assistant_links(a.sender):
        # The orchestrators' link: codeteam2's say finds the peer, forwards and writes the link log line.
        print(_codeteam2(other, ["say", str(t.manifest), a.channel, a.sender, kind, a.to, text]), end="")
        return
    # An assistant's own link: codeteam2's link branch posts it locally, so it is forwarded here to the peer's
    # orchestrator and logged in the assistant's link log once the peer accepted it.
    _codeteam2(other, ["say", str(_peer_manifest(t, other)), "general", a.sender, kind, "orc",
                       f"[from team {t.product}] {text}"])
    line = f"{host.datetime.now():%Y-%m-%d %H:%M} | {a.sender} | {kind} {a.to} | {text}\n"
    channel_path.parent.mkdir(parents=True, exist_ok=True)
    with channel_path.open("a") as f:
        f.write(line)
    print(line, end="")
