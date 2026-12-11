import re

DEFN = re.compile(r"^\^?\s*(pub(\(\w+\))?\s+)?(fn|func|def|struct|class|enum|protocol|trait|impl|extension|"
                  r"actor|typealias|type|let|var|const|static)\s+([A-Za-z_][A-Za-z0-9_]*)")
