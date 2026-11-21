# install_land_check: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def install_land_check(team: Team, a: dict) -> str | None:
    try:
        if a.get("local"):                           # a clone on this machine (teams without alphallm)
            if not Path(a["path"], ".git").exists():
                r = git(team.repo, "clone", "-q", "--shared", "--no-checkout", str(team.repo), a["path"], check=False)
                if r.returncode:
                    return r.stderr.strip()
                codeteam_tm.exclude([Path(a["path"])])    # the validation clone and its builds (Q-58)
            root_links(team, a["path"])
            tmp = Path(a["path"], ".git", "land-check.new")  # rename so a running shell keeps reading its copy
            tmp.write_text(REMOTE_CHECK)
            os.replace(tmp, Path(a["path"], ".git", "land-check"))
            return None
        r = ssh(a, f"mkdir -p ~/bin && cat > ~/bin/land-check.new && chmod +x ~/bin/land-check.new && "
                   f"mv ~/bin/land-check.new ~/bin/land-check && cd {a['path']} && git rev-parse --git-dir",
                timeout=60, input=REMOTE_CHECK)
        if r.returncode:
            return r.stderr.strip()
        ms = int(a.get("slow_ms", 0))
        conf = (f"OTHER_SWIFT_FLAGS = $(inherited) -Xfrontend -warn-long-function-bodies={ms} "
                f"-Xfrontend -warn-long-expression-type-checking={ms}\n") if ms else ""
        ssh(a, "cat > ~/land-slow.xcconfig.new && mv ~/land-slow.xcconfig.new ~/land-slow.xcconfig" if ms
            else "rm -f ~/land-slow.xcconfig", timeout=60, input=conf)
        return None
    except (OSError, SystemExit, subprocess.TimeoutExpired) as ex:
        return str(ex)
