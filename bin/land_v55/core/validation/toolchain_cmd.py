# toolchain_cmd: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def toolchain_cmd(a):
    return "; ".join(a.get("toolchain", ["xcodebuild -version", "rustc --version", "python3 --version"]))
