# front_matter: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Four private helpers in one file: _version has several users; the single users of _bump (document_targets)
# and _set_front (write_stamp_documents) come later in load order, and _add_entry has no caller.

def _version(text):
    if not text.startswith("---"):
        return None
    head = text.split("\n---", 1)[0]
    m = FRONT_VERSION.search(head)
    return tuple(int(x or 0) for x in m.groups()) if m else None


def _bump(v, level):
    return (v[0] + 1, 0, 0) if level == "major" else (v[0], v[1] + 1, 0) if level == "minor" else (v[0], v[1], v[2] + 1)


def _set_front(text, ver, date):
    head, rest = text.split("\n---", 1)
    head = re.sub(r"^version:.*$", f"version: {'.'.join(map(str, ver))}", head, count=1, flags=re.M)
    head = re.sub(r"^date:.*$", f"date: {date}", head, count=1, flags=re.M) if re.search(r"^date:", head, re.M) \
        else head + f"\ndate: {date}"
    return head + "\n---" + rest


def _add_entry(text, ver, date, entry):
    block = f"### {'.'.join(map(str, ver))} -- {date}\n\n{entry.strip()}\n\n"
    m = re.search(r"^## Changelog[^\n]*\n+", text, re.M)
    if m:
        return text[:m.end()] + block + text[m.end():]
    return text.rstrip("\n") + "\n\n## Changelog\n\n" + block
