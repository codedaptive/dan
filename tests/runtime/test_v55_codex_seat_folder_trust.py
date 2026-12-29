import json
import tomllib

import pytest

from dan.runtime.codex_seat_folder_trust import codex_seat_folder_trust


@pytest.mark.parametrize("case", [
    "root-and-seats", "normalize-and-deduplicate", "existing-projects", "quoted-path",
    "internal-symlink", "outside", "sibling-prefix", "dotdot-escape", "symlink-escape",
    "existing-outside", "existing-sibling-prefix", "existing-extra-key",
    "existing-non-normalized", "existing-missing-trust", "existing-untrusted",
    "approval-missing-trust", "approval-untrusted",
    "repo-root-added", "repo-root-present", "repo-root-sibling", "repo-root-descendant",
])
def test_codex_seat_folder_trust(shared_files, tmp_path, case):
    root = tmp_path / "team"
    outside = tmp_path / "outside"
    for folder in (root / "design", root / "zwt" / "runtime", root / 'seat "quoted"', outside):
        shared_files.ensure_folder(folder)
    shared_files.symlink(root / "alias", root / "design")
    shared_files.symlink(root / "escape", outside)
    original = (
        'model_provider = "proxy"\n'
        '[model_providers.proxy]\nbase_url = "https://example.invalid"\n'
        '[hooks.state."ccdan@dan-toy:hook"]\ntrusted_hash = "approved"\n'
        '[tui]\nenabled = true\n'
        f'[projects.{json.dumps(str(root / "design"))}]\ntrust_level = "trusted"\n'
        f'[projects.{json.dumps(str(root / "already-trusted"))}]\ntrust_level = "trusted"\n'
    )
    cases = {
        "root-and-seats": ([root, root / "design", root / "zwt/runtime"],
                           [root, root / "design", root / "zwt/runtime"], None),
        "normalize-and-deduplicate": ([root / "design/../zwt/runtime", root / "zwt/runtime"],
                                      [root / "zwt/runtime"], None),
        "existing-projects": ([root / "design"], [root / "design"], None),
        "quoted-path": ([root / 'seat "quoted"'], [root / 'seat "quoted"'], None),
        "internal-symlink": ([root / "alias"], [root / "alias"], None),
        "outside": ([root / "design", outside], None, str(outside)),
        "sibling-prefix": ([tmp_path / "team-other"], None, str(tmp_path / "team-other")),
        "dotdot-escape": ([root / "../outside"], None, str(root / "../outside")),
        "symlink-escape": ([root / "design", root / "escape"], None, str(root / "escape")),
        "existing-outside": ([root / "design"], None, str(outside)),
        "existing-sibling-prefix": ([root / "design"], None, str(tmp_path / "team-other")),
        "existing-extra-key": ([root / "design"], None, "note"),
        "existing-non-normalized": ([root / "design"], None, str(root / "design/../other")),
        "existing-missing-trust": ([root / "design"], None, str(root / "other")),
        "existing-untrusted": ([root / "design"], None, str(root / "other")),
        "approval-missing-trust": ([root / "upgrade"], [root / "upgrade"], None),
        "approval-untrusted": ([root / "upgrade"], [root / "upgrade"], None),
        "repo-root-added": ([root / "design"], [root / "design", outside], None),
        "repo-root-present": ([root / "design"], [root / "design", outside], None),
        "repo-root-sibling": ([root / "design"], None, str(tmp_path / "outside-other")),
        "repo-root-descendant": ([root / "design"], None, str(outside / "child")),
    }
    cwds, granted, offending = cases[case]
    kwargs = {"repo_root": outside} if case.startswith("repo-root-") else {}
    if case in {"existing-outside", "existing-sibling-prefix", "existing-non-normalized",
                "repo-root-sibling", "repo-root-descendant"}:
        original += f'[projects.{json.dumps(offending)}]\ntrust_level = "trusted"\n'
    if case == "repo-root-present":
        original += f'[projects.{json.dumps(str(outside))}]\ntrust_level = "trusted"\n'
    if case == "existing-extra-key":
        original += f'[projects.{json.dumps(str(root / "extra"))}]\ntrust_level = "trusted"\nnote = "keep"\n'
    if case in {"existing-missing-trust", "existing-untrusted", "approval-missing-trust", "approval-untrusted"}:
        path = offending if offending is not None else str(root / "upgrade")
        original += f'[projects.{json.dumps(path)}]\n'
        if case in {"existing-untrusted", "approval-untrusted"}:
            original += 'trust_level = "untrusted"\n'
    if offending is not None:
        with pytest.raises(ValueError) as error:
            codex_seat_folder_trust(shared_files, root, cwds, original, **kwargs)
        assert offending in str(error.value)
        return
    expected = tomllib.loads(original)
    for path in granted:
        expected["projects"].setdefault(str(path), {})["trust_level"] = "trusted"
    assert tomllib.loads(codex_seat_folder_trust(shared_files, root, cwds, original, **kwargs)) == expected
