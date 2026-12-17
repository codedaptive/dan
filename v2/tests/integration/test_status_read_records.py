# codechi:test zut


from status_counts.read_records import read_records



def test_integration_read_records_skips_bad_and_non_object_lines_in_order(tmp_path):
    path = tmp_path / "session.jsonl"
    path.write_text('{"n":1}\nnot-json\n[1,2]\nnull\n{"n":2}\n')
    assert list(read_records(path)) == [{"n": 1}, {"n": 2}]
