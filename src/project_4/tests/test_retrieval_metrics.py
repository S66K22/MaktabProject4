import unittest

from qdrant_client.models import ScoredPoint

from project_4.evaluation.retrieval_metrics import (complete_evidence_at_k,
                                                    evaluate_query,
                                                    evidence_coverage_at_k,
                                                    first_evidence_rank,
                                                    reciprocal_rank_at_k)


class TestRetrievalMetrics(unittest.TestCase):
    @staticmethod
    def make_point(
        point_id=1,
        local_path="notice/image.jpg",
        page_index=1,
        start_index=0,
    ):
        return ScoredPoint(
            id=point_id,
            version=0,
            score=0.8,
            payload={
                "chunk_id": f"chunk-{point_id}",
                "page_content": "متن آزمایشی",
                "metadata": {
                    "document_id": "notice",
                    "local_path": local_path,
                    "page_index": page_index,
                    "start_index": start_index,
                },
            },
        )

    @staticmethod
    def make_group(start_index=0, alternatives=None):
        matching_chunks = [
            {
                "local_path": "notice/image.jpg",
                "page_index": 1,
                "start_index": start_index,
            }
        ]

        if alternatives:
            matching_chunks.extend(alternatives)

        return {
            "evidence_id": f"E-{start_index}",
            "document_id": "notice",
            "quote": "متن آزمایشی",
            "matching_chunks": matching_chunks,
        }

    @staticmethod
    def make_query(groups):
        return {
            "query_id": "Q001",
            "answerable": True,
            "evidence_requirement": "all",
            "evidence": groups,
        }

    def test_first_evidence_rank(self):
        points = [
            self.make_point(1, start_index=100),
            self.make_point(2, start_index=0),
            self.make_point(3, start_index=0),
        ]

        # Return the first matching position, using one-based ranks.
        self.assertEqual(
            first_evidence_rank(points, self.make_group()),
            2,
        )

    def test_empty_results_have_no_evidence_rank(self):
        self.assertIsNone(first_evidence_rank([], self.make_group()))

    def test_unmatched_results_have_no_evidence_rank(self):
        points = [self.make_point(start_index=100)]

        self.assertIsNone(first_evidence_rank(points, self.make_group()))

    def test_correct_notice_footer_is_not_answer_evidence(self):
        footer = self.make_point(start_index=900)

        self.assertIsNone(first_evidence_rank([footer], self.make_group(0)))

    def test_every_location_field_must_match(self):
        mismatches = [
            {"local_path": "other/image.jpg"},
            {"page_index": 2},
            {"start_index": 100},
        ]

        for fields in mismatches:
            with self.subTest(fields=fields):
                point = self.make_point(**fields)
                self.assertIsNone(first_evidence_rank([point], self.make_group()))

    def test_alternative_matching_chunk_is_accepted(self):
        group = self.make_group(
            alternatives=[
                {
                    "local_path": "notice/image.jpg",
                    "page_index": 1,
                    "start_index": 80,
                }
            ]
        )

        for start_index in (0, 80):
            with self.subTest(start_index=start_index):
                point = self.make_point(start_index=start_index)
                self.assertEqual(
                    first_evidence_rank([point], group),
                    1,
                )

    def test_coverage_and_completeness(self):
        cases = [
            ([1], 5, 1.0, True),
            ([2, 4], 3, 0.5, False),
            ([2, 4], 5, 1.0, True),
            ([None], 5, 0.0, False),
            ([1, None], 5, 0.5, False),
            ([5], 5, 1.0, True),
            ([6], 5, 0.0, False),
            ([None, None], 5, 0.0, False),
            # One chunk can satisfy two distinct evidence groups.
            ([2, 2], 3, 1.0, True),
        ]

        for ranks, k, coverage, complete in cases:
            with self.subTest(ranks=ranks, k=k):
                self.assertAlmostEqual(
                    evidence_coverage_at_k(ranks, k),
                    coverage,
                )
                self.assertIs(
                    complete_evidence_at_k(ranks, k),
                    complete,
                )

    def test_reciprocal_rank(self):
        cases = [
            (1, 5, 1.0),
            (2, 5, 0.5),
            (4, 5, 0.25),
            (5, 5, 0.2),
            (6, 5, 0.0),
            (None, 5, 0.0),
        ]

        for rank, k, expected in cases:
            with self.subTest(rank=rank, k=k):
                self.assertAlmostEqual(
                    reciprocal_rank_at_k(rank, k),
                    expected,
                )

    def test_invalid_cutoff_types(self):
        functions = [
            (evidence_coverage_at_k, [1]),
            (complete_evidence_at_k, [1]),
            (reciprocal_rank_at_k, 1),
        ]

        for function, argument in functions:
            for k in (True, False, 1.5, "5", None):
                with self.subTest(function=function.__name__, k=k):
                    with self.assertRaises(TypeError):
                        function(argument, k)

    def test_nonpositive_cutoffs(self):
        functions = [
            (evidence_coverage_at_k, [1]),
            (complete_evidence_at_k, [1]),
            (reciprocal_rank_at_k, 1),
        ]

        for function, argument in functions:
            for k in (0, -1):
                with self.subTest(function=function.__name__, k=k):
                    with self.assertRaises(ValueError):
                        function(argument, k)

    def test_invalid_rank_lists(self):
        for function in (
            evidence_coverage_at_k,
            complete_evidence_at_k,
        ):
            for ranks in (None, 1, "1", (1,)):
                with self.subTest(function=function.__name__, ranks=ranks):
                    with self.assertRaises(TypeError):
                        function(ranks, 5)

            with self.subTest(function=function.__name__, ranks=[]):
                with self.assertRaises(ValueError):
                    function([], 5)

    def test_invalid_rank_item_types(self):
        for rank in (True, False, 1.5, "1", [], {}):
            for function in (
                evidence_coverage_at_k,
                complete_evidence_at_k,
            ):
                with self.subTest(function=function.__name__, rank=rank):
                    with self.assertRaises(TypeError):
                        function([rank], 5)

            with self.subTest(function="reciprocal_rank", rank=rank):
                with self.assertRaises(TypeError):
                    reciprocal_rank_at_k(rank, 5)

    def test_nonpositive_ranks(self):
        for rank in (0, -1):
            for function in (
                evidence_coverage_at_k,
                complete_evidence_at_k,
            ):
                with self.subTest(function=function.__name__, rank=rank):
                    with self.assertRaises(ValueError):
                        function([rank], 5)

            with self.assertRaises(ValueError):
                reciprocal_rank_at_k(rank, 5)

    def test_evaluate_query_single_evidence(self):
        points = [
            self.make_point(1, start_index=100),
            self.make_point(2, start_index=0),
        ]
        query = self.make_query([self.make_group()])

        result = evaluate_query(points, query, ks=(1, 3, 5))

        self.assertEqual(result["query_id"], "Q001")
        self.assertEqual(result["ranks"], [2])
        self.assertEqual(set(result["metrics"]), {"1", "3", "5"})

        self.assertEqual(
            result["metrics"]["1"],
            {
                "coverage": 0.0,
                "complete": False,
                "reciprocal_rank": 0.0,
            },
        )

        for k in ("3", "5"):
            self.assertEqual(
                result["metrics"][k],
                {
                    "coverage": 1.0,
                    "complete": True,
                    "reciprocal_rank": 0.5,
                },
            )

    def test_evaluate_query_multiple_evidence(self):
        points = [
            self.make_point(1, start_index=100),
            self.make_point(2, start_index=0),
            self.make_point(3, start_index=200),
            self.make_point(4, start_index=400),
            self.make_point(5, start_index=500),
        ]
        query = self.make_query(
            [
                self.make_group(0),
                self.make_group(400),
            ]
        )

        result = evaluate_query(points, query)

        self.assertEqual(result["ranks"], [2, 4])
        self.assertEqual(
            result["metrics"]["3"],
            {
                "coverage": 0.5,
                "complete": False,
                "reciprocal_rank": 0.5,
            },
        )
        self.assertEqual(
            result["metrics"]["5"],
            {
                "coverage": 1.0,
                "complete": True,
                "reciprocal_rank": 0.5,
            },
        )

    def test_evaluate_query_missing_first_group(self):
        query = self.make_query(
            [
                self.make_group(0),
                self.make_group(400),
            ]
        )
        points = [
            self.make_point(1, start_index=100),
            self.make_point(2, start_index=400),
        ]

        result = evaluate_query(points, query, ks=(3,))

        self.assertEqual(result["ranks"], [None, 2])
        self.assertEqual(
            result["metrics"]["3"],
            {
                "coverage": 0.5,
                "complete": False,
                "reciprocal_rank": 0.5,
            },
        )

    def test_evaluate_query_empty_results(self):
        query = self.make_query(
            [
                self.make_group(0),
                self.make_group(400),
            ]
        )

        result = evaluate_query([], query)

        self.assertEqual(result["ranks"], [None, None])

        for metrics in result["metrics"].values():
            self.assertEqual(
                metrics,
                {
                    "coverage": 0.0,
                    "complete": False,
                    "reciprocal_rank": 0.0,
                },
            )

    def test_evaluate_query_validates_inputs(self):
        query = self.make_query([self.make_group()])

        cases = [
            (None, query, (1,), TypeError),
            ([object()], query, (1,), TypeError),
            ([], None, (1,), TypeError),
            ([], query, "5", TypeError),
            ([], query, (), ValueError),
            ([], query, (True,), TypeError),
            ([], query, (0,), ValueError),
        ]

        for points, benchmark, ks, error in cases:
            with self.subTest(points=points, benchmark=benchmark, ks=ks):
                with self.assertRaises(error):
                    evaluate_query(points, benchmark, ks=ks)

    def test_evaluate_query_rejects_missing_evidence(self):
        for evidence in (None, []):
            with self.subTest(evidence=evidence):
                query = self.make_query(evidence)
                with self.assertRaises(ValueError):
                    evaluate_query([], query)

    def test_evaluate_query_rejects_unanswerable_queries(self):
        query = self.make_query([self.make_group()])
        query["answerable"] = False

        with self.assertRaises(ValueError):
            evaluate_query([], query)

    def test_evaluate_query_accepts_list_of_cutoffs(self):
        query = self.make_query([self.make_group()])
        result = evaluate_query([], query, ks=[1, 3])

        self.assertEqual(set(result["metrics"]), {"1", "3"})


if __name__ == "__main__":
    unittest.main()
