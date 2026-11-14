from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def finding_line(x: dict) -> str:
    """A finding as one line: a finding on a published change names the change, any other its work orders."""
    about = f"change {x['change_id'][:12]}" if x.get("change_id") else f"wos {','.join(x['wos'])}"
    return (f"{x['id']}  {x['state']}  sev {x['severity']} {x['kind']}  zone {x['zone']}  {about}  "
            f"by {'+'.join([x['by'], *x['also']])}  {x['where']}: {x['what'][:100]}"
            + (f"  fixed by {x['fixed_by']}" if x.get("fixed_by") else ""))
