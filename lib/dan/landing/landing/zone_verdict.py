import re

ZONE_VERDICT = re.compile(r"zone-test: (HUNG(?=$|:| \()|(?:PASS|FAIL|BROKEN|SKIPPED)(?=$|[ :(]))")
