def publish_web(case):
    repo, git, wuji = case.repo, case.git, case.ports.history.wuji
    (case.web / "web/partner.py").write_text("def partner():\n    return 2\n")
    git(case.web, "add", "web/partner.py")
    git(case.web, "commit", "-m", "web change")
    git(repo, "branch", "integration", case.old)
    squash = wuji.squash(repo, "web", "web change")["commit"]
    wuji.add_evidence(repo, "approval", squash)
    wuji.land(repo, squash)
    tip = git(repo, "rev-parse", "integration")
    wuji.add_evidence(repo, "g7-passed", tip)
    git(repo, "checkout", "--detach")
    wuji.publish(repo)
    return git(repo, "rev-parse", "main")
