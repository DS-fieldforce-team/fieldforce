"""Every A and C test in docs/security-test-plan.md has a test here named after its number.

A test called test_c4_... covers C4. If someone adds a row to the plan and forgets the test (or
renames a test and loses the number), this fails and names the missing id.
"""

import re
from pathlib import Path

PLAN = Path(__file__).parents[3] / "docs" / "security-test-plan.md"
TESTS = Path(__file__).parent

# Rows that are checked by a person in code review, not by a test.
REVIEW_ONLY = {"C9"}


def plan_ids() -> set[str]:
    return set(re.findall(r"^\| ([AC]\d+) \|", PLAN.read_text(), flags=re.MULTILINE))


def ids_in_tests() -> set[str]:
    found: set[str] = set()
    for path in TESTS.glob("test_*.py"):
        found |= {i.upper() for i in re.findall(r"def test_([ac]\d+)_", path.read_text())}
    return found


def test_the_plan_has_rows_to_check():
    ids = plan_ids()
    assert {"A1", "A17", "C1", "C11"} <= ids, ids


def test_every_a_and_c_row_in_the_plan_has_a_test():
    missing = plan_ids() - ids_in_tests() - REVIEW_ONLY
    assert not missing, f"no test named test_<id>_... for: {sorted(missing)}"


def test_review_only_rows_really_are_in_the_plan():
    assert REVIEW_ONLY <= plan_ids()
