from pathlib import Path


def decision_rows(pattern="*.json"):
    import json

    tables = Path(__file__).resolve().parents[3] / "zone/tests/hook_cases"
    for table in sorted(tables.glob(pattern)):
        for i, group in enumerate(json.loads(table.read_text())):
            for j, row in enumerate(group["cases"]):
                yield f"{table.stem}-{i}-{j}", group["setup"], row
