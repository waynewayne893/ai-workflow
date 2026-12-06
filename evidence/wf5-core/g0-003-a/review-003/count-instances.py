"""Measure fixture and nested FakeStarter instances without editing the implementation."""
from collections import Counter
import json
from pathlib import Path
from threading import Lock
import sys
import unittest
from unittest.mock import patch

from mock import FakeStarter

stats = Counter()
guard = Lock()
recorded = {}
original_submit, original_start = FakeStarter.submit, FakeStarter._start


def submit(self, *args, **kwargs):
    with guard:
        stats["submit"] += 1
    return original_submit(self, *args, **kwargs)


def start(self, *args, **kwargs):
    instance = original_start(self, *args, **kwargs)
    with guard:
        stats["created"] += 1
    return instance


class Counts(unittest.TextTestResult):
    def startTest(self, test):
        stats.clear()
        super().startTest(test)

    def stopTest(self, test):
        recorded[test.id()] = dict(stats)
        super().stopTest(test)


with patch.object(FakeStarter,"submit",submit), patch.object(FakeStarter,"_start",start):
    suite=unittest.defaultTestLoader.discover('.')
    result=unittest.TextTestRunner(resultclass=Counts,verbosity=2).run(suite)
totals={k:sum(x.get(k,0) for x in recorded.values()) for k in ("submit","created")}
Path(sys.argv[1]).write_text(json.dumps({"totals":totals,"cases":recorded,"tests":result.testsRun,
    "scope":"FakeStarter methods invoked by test process, includes nested fixtures"},indent=2)+"\n")
sys.exit(0 if result.wasSuccessful() else 1)
