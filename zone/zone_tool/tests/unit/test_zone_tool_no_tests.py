"""zone-tool covered reads a NO TESTS record as covered."""
import json


def test_covered_reports_each_result_in_sorted_record_path_order(zt, patch_zt, tmp_path, capsys):
    patch_zt("top", lambda: tmp_path)
    patch_zt("code_hash", lambda *args: "hash")
    (tmp_path / ".test-record-b.json").write_text(json.dumps({"key": "b", "result": "NO TESTS", "hash": "hash"}))
    (tmp_path / ".test-record-a.json").write_text(json.dumps({"key": "a", "result": "PASS", "hash": "hash"}))
    assert zt.cmd_covered([]) == 0
    output = capsys.readouterr().out
    assert output.index("a (PASS)") < output.index("b (NO TESTS)")
