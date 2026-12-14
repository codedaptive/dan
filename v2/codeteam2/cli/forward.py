import datetime as dt
import os
from pathlib import Path

from dan.team.constants import CODETEAM2


def forward(team, rt, a, kind, name, manifest, text, to="orc") -> bool:
    """Hand the message to the other team's own store (to its session `to`, its orchestrator by default), and record
    it here as forwarded. True when the other team's say exited 0."""
    import subprocess
    # Resolved, because the other team is named by its manifest's stem: a symlink teams/jin-team.toml into
    # team-jin/team/manifest/jin.toml must read as jin.
    manifest = Path(manifest).resolve()
    # The other team's say must not judge this team's sender against this session.
    # --no-wake rides on: the other team's say holds it for its sleeping recipient.
    # The manifest stays straight after `say`: the mail route's queue translates only that word for another machine.
    hold = ["--no-wake"] if getattr(a, "no_wake", False) else []
    r = subprocess.run([str(CODETEAM2), "say", str(manifest), *hold, "general", a.sender, kind, to,
                        f"[from team {team.product}] {text}"], capture_output=True, text=True,
                       env={k: v for k, v in os.environ.items() if k != "CODETEAM_SESSION"})
    mid = rt.store.add(a.channel, a.sender, kind, name, "codeteam", text)
    rt.store.mark(mid, "delivered", f"forwarded to {manifest.stem}" if r.returncode == 0 else
                  f"forward to {manifest.stem} failed: {(r.stderr or r.stdout).strip()[:200]}")
    # A link: message reaches the other side only, so it gets no line in this team's logs (a link channel would fall
    # through to general.log); the caller writes the link's own log line after a successful forward.
    if not a.channel.startswith("link:"):
        team.mirror_to_channel_log(a.channel, a.sender, kind, name, text)
    print(f"{dt.datetime.now().strftime('%Y-%m-%d %H:%M')} | #{mid} | {a.sender} | {kind} {name} -> team "
          f"{manifest.stem}{'' if r.returncode == 0 else ' (FAILED)'} | {text}")
    return r.returncode == 0
