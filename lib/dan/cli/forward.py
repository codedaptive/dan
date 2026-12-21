import re

from dan.team.constants import CODETEAM2
from dan.timefmt.stamp import Stamp, stamp


def forward(ports, team, rt, a, kind, name, manifest, text, to="orc") -> bool:
    """Hand the message to the other team's own store (to its session `to`, its orchestrator by default), and record
    it here as forwarded, or as queued for another machine when that say queued it there. True when the other team's
    say exited 0."""
    manifest = ports.files.resolve(manifest)
    hold = ["--no-wake"] if getattr(a, "no_wake", False) else []
    r = ports.proc.run([str(CODETEAM2), "say", str(manifest), *hold, "general", a.sender, kind, to,
                        f"[from team {team.product}] {text}"], stdin=None,
                       env={k: v for k, v in ports.env.items() if k != "CODETEAM_SESSION"})
    queued = re.search(r"^[\d-]+ [\d:]+ \| (queued for \S+) \|", r.text(), re.M) if r.returncode == 0 else None
    mid = rt.store.add(a.channel, a.sender, kind, name, "codeteam", text)
    rt.store.mark(mid, "delivered", queued[1] if queued else f"forwarded to {manifest.stem}" if r.returncode == 0 else
                  f"forward to {manifest.stem} failed: {(r.error_text() or r.text()).strip()[:200]}")
    if not a.channel.startswith("link:"):
        team.mirror_to_channel_log(a.channel, a.sender, kind, name, text)
    outcome = f", {queued[1]}" if queued else "" if r.returncode == 0 else " (FAILED)"
    ports.out(f"{stamp(ports.clock.now(), Stamp.MESSAGE)} | #{mid} | {a.sender} | {kind} {name} -> team "
          f"{manifest.stem}{outcome} | {text}")
    return r.returncode == 0
