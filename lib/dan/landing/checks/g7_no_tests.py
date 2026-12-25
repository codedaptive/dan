import re

from dan.landing.landing.outcomes import SUMMARY_LINE

_NO_TESTS_LINE = re.compile(r"^test-one: (.+): no tests$", re.M)


def g7_no_tests(result: dict) -> None:
    """Fail a passed step whose output says it selected no tests and holds no summary of any other verdict."""
    if result["outcome"] != "PASS":
        return
    text = result["text"]
    verdicts = {summary["verdict"] for summary in SUMMARY_LINE.finditer(text)}
    if verdicts - {"NO TESTS"} or not (verdicts or _NO_TESTS_LINE.search(text)):
        return
    reason = f"{result['name']}: selected no tests (NO TESTS): a step that runs no test is no pass"
    result["outcome"] = "FAIL"
    result["tail"] = [*result["tail"], reason]
    result["text"] = "\n".join([*text.splitlines(), reason, ""])
