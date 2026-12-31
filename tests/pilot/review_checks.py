"""Run the Story review suite in its own process and record unittest IDs."""

from collections import Counter
import glob
import json
from pathlib import Path
import sys
import unittest


class ReviewResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed: list[str] = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed.append(test.id())

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is None:
            self.passed.append(subtest.id())


if __name__ == "__main__":
    loader = unittest.defaultTestLoader
    if sys.argv[2:]:
        suite = unittest.TestSuite(loader.discover(".", pattern=glob.escape(name)) for name in sys.argv[2:])
    else:
        suite = loader.discover(".")
    result = unittest.TextTestRunner(verbosity=2, resultclass=ReviewResult).run(suite)
    assert isinstance(result, ReviewResult)
    counts = Counter(result.passed)
    for outcomes in (result.failures, result.errors, result.skipped, result.expectedFailures):
        counts.update(test.id() for test, _ in outcomes)
    counts.update(test.id() for test in result.unexpectedSuccesses)
    Path(sys.argv[1]).write_text(json.dumps({
        "passed": sorted(result.passed),
        "failed": [test.id() for test, _ in result.failures],
        "other_failures": bool(result.errors or result.unexpectedSuccesses),
        "repeated": sorted(test for test, count in counts.items() if count > 1),
    }))
    sys.exit(not result.wasSuccessful())
