"""(argv, shown) for a crate's cross check: cargo check of DIR's Cargo.toml for one rustup target triple."""
import shlex


def _target_check_command(d, target, *, ports):
    """(argv, shown): `cargo check --manifest-path <d>/Cargo.toml --all-targets --target <target>`, run through
    zone-tool's own checkout's bin/cargo. shown is argv shell-quoted."""
    # bin/cargo execs `codeteam-slot cargo` (the build queue) with these arguments unchanged: a bare `cargo` would
    # start a cross build outside the queue, beside every other team's builds.
    argv = [str(ports.root / "bin/cargo"), "check", "--manifest-path", f"{d}/Cargo.toml",
            "--all-targets", "--target", target]
    return argv, shlex.join(argv)
