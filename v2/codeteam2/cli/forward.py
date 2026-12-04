import datetime as dt
import os

from ..team import CODETEAM2


def forward(team, rt, a, kind, name, manifest, text):
    """Hand the message to the other team's own store (its orchestrator), and record it here as forwarded."""
    import subprocess
    # The other team's say must not judge this team's sender against this session.
    # --no-wake rides on: the other team's say holds it for its sleeping orchestrator.
    hold = ["--no-wake"] if getattr(a, "no_wake", False) else []
    r = subprocess.run([str(CODETEAM2), "say", *hold, str(manifest), "general", a.sender, kind, "orc",
                        f"[from team {team.product}] {text}"], capture_output=True, text=True,
                       env={k: v for k, v in os.environ.items() if k != "CODETEAM_SESSION"})
    mid = rt.store.add(a.channel, a.sender, kind, name, "codeteam", text)
    rt.store.mark(mid, "delivered", f"forwarded to {manifest.stem}" if r.returncode == 0 else
                  f"forward to {manifest.stem} failed: {(r.stderr or r.stdout).strip()[:200]}")
    team.mirror_to_channel_log(a.channel, a.sender, kind, name, text)
    print(f"{dt.datetime.now().strftime('%Y-%m-%d %H:%M')} | #{mid} | {a.sender} | {kind} {name} -> team "
          f"{manifest.stem}{'' if r.returncode == 0 else ' (FAILED)'} | {text}")
