from dan.fakes.promotion import FakePolicy
from dan.landing.records.evidence import add_evidence, record_publish_evidence
from dan.landing.records.record_result import record_result
from dan.landing.shared.records import save_record


def publish_web(case):
    repo, git, ports, team = case.repo, case.git, case.ports, case.team
    wuji = ports.history.wuji
    ports.promotion = FakePolicy(())
    (case.web / "web/partner.py").write_text("def partner():\n    return 2\n")
    git(case.web, "add", "web/partner.py")
    git(case.web, "commit", "-m", "web change", "-m", "Wuji-Request: rwt-validation-publish-web")
    git(repo, "branch", "integration", case.old)
    squash = wuji.squash(repo, "web", "web change")["commit"]
    approval = team.dir / "approvals" / f"{squash}.json"
    ports.files.ensure_folder(approval.parent)
    save_record(ports, approval, {"commit_id": squash, "zone": "web"})
    record_result(ports, team, "approval", "pass", squash, "web", "codeteam-land", [f"land/approvals/{squash}.json"])
    add_evidence(ports, team, "approval", squash)
    wuji.land(repo, squash)
    record_publish_evidence(ports, team, {"zone": "web", "commit": squash}, True, False)
    git(repo, "checkout", "--detach")
    wuji.publish(repo)
    return git(repo, "rev-parse", "main")
