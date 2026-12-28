import re

WRITE_MODE = re.compile(r"""(['"])(?=[rbt]{0,2}[wax+])[rwaxbt+]{1,3}\1""")
