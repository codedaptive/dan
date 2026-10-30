"""Runner library for the change-reviewer replay harness (reviewer-replay/DESIGN.md, "Library contract (rr/)").

Modules: cases (case and answer files), clone (leak-free clone, leak check, commit dating), timecap (capped run),
fingerprint (setup hash), modelline (R5 model lines), rewrite (brief path rewrite), sandbox (the run's boundary:
network, home reads, writes), cargohome (the run's CARGO_HOME: the cargo registry and git caches, checked), results (the live results folder, written by the parent only), setup (the setup-only steps run.py drives).
"""
