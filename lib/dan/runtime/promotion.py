from __future__ import annotations

from dan.manifest.landing import landing
from dan.runtime.roles_landing import landing_promotion_v55

from .resources import Resources


class Promotion(Resources):

    def landing_promotion(self, t):
        return landing_promotion_v55(self, t)

    def promotion_text(self, t):
        if landing(t):
            return self.landing_promotion(t)
        if t.lab:
            return (
                f"This team is a lab. Lanes squash each feature straight onto `{t.base}` with "
                "push-up; there is no integration step. You name the features, coordinate "
                "requests between lanes and keep linked teams informed."
            )
        who = " and ".join(self.deciders(t))
        return (
            f"Work moves up as named features. You choose each feature's name and give it to "
            f"the lanes with the work.\n\n"
            f"1. When a set of features on `{t.exchange}` is settled, post a REQUEST naming the set "
            f"on General addressed to {','.join(x for x in (t.builder, t.guard) if x) or 'yourself'}.\n"
            f"2. Each of {who} posts READY when satisfied: "
            f"`{t.cmd('ready')} <you> integrate <feature> ...`.\n"
            f'3. {t.builder or "You"} runs `{t.cmd("integrate")} -m "<summary>" <feature> ...`, '
            f"which squashes the set onto `{t.integration}`.\n"
            f"4. When `{t.integration}` is settled, the same three post READY for `promote`, and "
            f'{t.builder or "you"} runs `{t.cmd("promote")} -m "<summary>"`.\n'
            f"5. When a feature is on `{t.integration}` and working, approve it: "
            f"`{t.cmd('approve')} <feature>`. Its lanes then remove its worker worktrees."
        )
