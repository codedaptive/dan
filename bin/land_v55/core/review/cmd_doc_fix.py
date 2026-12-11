# cmd_doc_fix: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_doc_fix(team: Team, a) -> None:
    """A pending Stage 3 reviewer commits its comment and doc fixes, and its test moves into integration or validation,
    in the work order's tree onto the reviewed tip, which moves in every record under one Lock: Stage 2 stands,
    nothing rebuilds or tests, the review stays pending (D574; Bob via creator #4750: "Only changes to code go back
    through the entire process."). Under the same Lock the queue entry owes the integration step for the tests moved
    into integration and the record keeps the moves (D576)."""
    me = os.environ.get("CODETEAM_SESSION")
    row_path = team.dir / "reviews" / f"{safe(a.wo)}.json"
    with Lock(team):
        row = json.loads(row_path.read_text()) if row_path.exists() else None
        reason = doc_fix_reviewer(row, me)
        if reason:
            die(reason)
        try:
            message = doc_fix_message(a.message, me)
        except ValueError as e:
            die(f"{a.wo}: {e}")
        rec = team.wo(a.wo)
        records = doc_fix_records(team, rec, row_path, row)
        old = rec["tip"]
        try:
            doc_fix_move_tip(copy.deepcopy(rec), copy.deepcopy(records), old, "0" * 40, [])
        except ValueError as e:
            die(f"{a.wo}: its records do not hold {old[:10]} as its tip ({e}); run land again")
        new, changed, moves = doc_fix_commit(team, rec, message)
        doc_fix_move_tip(rec, records, old, new, changed)
        doc_fix_owe_moves(team, rec, records[0][1], moves)
        team.save_wo(rec)
        for path, record in records:
            save_record(path, record)
        git(rec["tree"], "read-tree", new)
        git(rec["tree"], "update-index", "-q", "--refresh")
    print(f"{a.wo}: doc-fix {new[:10]} committed; the tip moved, Stage 2 stands, the review stays pending.\n"
          f"  read it: git -C {rec['tree']} show {new}\n  then: codeteam-land {team.manifest} reviewed {a.wo}")
