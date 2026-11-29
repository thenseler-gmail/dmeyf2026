import math
from pathlib import Path
import unittest

from churn_pipeline.reception.domain import (
    Conflict, InvalidInput, OutOfOrder, Publication, Status, decide, metadata_hash, parse_month,
)


class DomainTests(unittest.TestCase):
    def test_calendar_month_and_exact_filename(self):
        self.assertEqual(parse_month("202012.csv"), 202012)
        for name in ("202013.csv", "202000.csv", "000001.csv", "20201.csv", "202001.CSV", "a202001.csv"):
            with self.subTest(name=name), self.assertRaises(InvalidInput):
                parse_month(name)

    def test_metadata_is_canonical_and_rejects_non_json(self):
        self.assertEqual(metadata_hash({"a": 1, "b": 2}), metadata_hash({"b": 2, "a": 1}))
        self.assertEqual(metadata_hash(None), metadata_hash({}))
        for value in ([1], {"a": math.nan}, {"a": Path("x")}, {"a": math.inf}):
            with self.subTest(value=value), self.assertRaises(InvalidInput):
                metadata_hash(value)

    def test_new_month_and_calendar_gap_keep_clara_policy(self):
        self.assertEqual(decide(202003, "a", "m", None, 202001), Status.RECEIVED)

    def test_identical_publication_does_not_depend_on_latest_month(self):
        published = Publication(202001, "a", "m", "id", "start", "end", "campaign")
        self.assertEqual(decide(202001, "a", "m", published, 202006), Status.ALREADY_PUBLISHED)

    def test_changed_data_or_metadata_conflict(self):
        published = Publication(202001, "a", "m", "id", "start", "end", "campaign")
        for sha, metadata in (("other", "m"), ("a", "other")):
            with self.subTest(sha=sha, metadata=metadata), self.assertRaises(Conflict):
                decide(202001, sha, metadata, published, 202001)

    def test_unpublished_old_month_is_rejected(self):
        with self.assertRaises(OutOfOrder):
            decide(202001, "a", "m", None, 202002)
