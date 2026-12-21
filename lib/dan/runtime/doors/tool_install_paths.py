from dan.paths.wuji import ccwuji_binary

TOOL_INSTALL_PATHS = {
    "ccting": ".local/bin/ccting",
    "cctao": ".local/bin/cctao",
    "ccwuji": ccwuji_binary(lambda path: path.removeprefix("~")).removeprefix("/"),
    "ccjin": ".local/lib/ccjin/ccjin",
}
