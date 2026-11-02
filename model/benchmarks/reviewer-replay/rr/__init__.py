"""Runner library for the change-reviewer replay harness (reviewer-replay/DESIGN.md, "Library contract (rr/)").

Modules: cases (case and answer files), clone (leak-free clone, leak check, commit dating), timecap (capped run),
fingerprint (setup hash), modelline (R5 model lines), rewrite (brief path rewrite), sandbox (the run's boundary:
network, home reads, writes, pseudo-terminals), swiftshim (the `swift` first on the run's PATH that adds
--disable-sandbox and the run's SwiftPM cache path), swiftpmcache (the run's copy of the SwiftPM repository cache,
moot-* left out, and the ~/.gitconfig that points the cached package URLs at it), cargohome (the run's CARGO_HOME:
the cargo registry and git caches, checked), results (the live results folder, written by the parent only), setup
(the setup-only steps run.py drives), warm (warm builds: the stable per-case run root, the pre-run of the zone's tests
that saves a case's clone and CARGO_HOME as its warm template, and the restore of that template into a run).
"""
