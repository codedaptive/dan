# doc_level: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

DOC_LEVEL = re.compile(r"^Doc-Level:[ \t]*(?:(\S+)[ \t]+)?(major|minor|patch)[ \t]*$", re.M | re.I)
