import copy
import unittest
from contextlib import closing

from qdrant_client import QdrantClient, models

from project_4.retrieval.filters import build_qdrant_filter


def spec(value):
    return {"must": [{"key": "page_index", "match": {"value": value}}]}


class TestBuildQdrantFilter(unittest.TestCase):
    def test_no_filter(self):
        for value in (None, {}):
            self.assertIsNone(build_qdrant_filter(value))
        self.assertEqual(build_qdrant_filter({"must": []}).must, [])

    def test_exact_values_and_input_unchanged(self):
        for value in (0, False, True, 2, " gold "):
            original = spec(value)
            before = copy.deepcopy(original)
            condition = build_qdrant_filter(original).must[0]
            self.assertEqual(condition.key, "metadata.page_index")
            self.assertEqual(condition.match.value, value)
            self.assertIs(type(condition.match.value), type(value))
            self.assertEqual(original, before)

    def test_invalid_inputs(self):
        cases = [
            ([], TypeError),
            ({"should": []}, ValueError),
            ({"must": None}, TypeError),
            ({"must": {}}, TypeError),
            ({"must": [1]}, TypeError),
            ({"must": [{"key": 1, "match": {"value": 1}}]}, TypeError),
            ({"must": [{"key": "  ", "match": {"value": 1}}]}, ValueError),
            ({"must": [{"key": "x"}]}, ValueError),
            ({"must": [{"key": "x", "match": None}]}, TypeError),
            ({"must": [{"key": "x", "match": {}}]}, ValueError),
            ({"must": [{"key": "x", "match": {"value": 1, "any": [1]}}]}, ValueError),
            ({"must": [{"key": "x", "match": {"value": 1}, "typo": 1}]}, ValueError),
        ]
        for value, error in cases:
            with self.subTest(value=value), self.assertRaises(error):
                build_qdrant_filter(value)
        for value in (None, 1.5, [], {}, "", "  "):
            with self.subTest(value=value), self.assertRaises((TypeError, ValueError)):
                build_qdrant_filter(spec(value))

    def test_invalid_ranges(self):
        cases = [
            None,
            {},
            {"bad": "2024-01-01T00:00:00Z"},
            {"gte": "2024-01-01"},
            {"gte": 123},
            {"gte": "invalid"},
            {"gte": "2025-01-01T00:00:00Z", "lt": "2024-01-01T00:00:00Z"},
            {"gte": "2024-01-01T00:00:00Z", "lt": "2024-01-01T00:00:00Z"},
            {"gt": "2024-01-01T00:00:00Z", "gte": "2024-01-01T00:00:00Z"},
        ]
        for bounds in cases:
            with (
                self.subTest(bounds=bounds),
                self.assertRaises((TypeError, ValueError)),
            ):
                build_qdrant_filter(
                    {"must": [{"key": "published_at", "range": bounds}]}
                )
        with self.assertRaises(ValueError):
            build_qdrant_filter(
                {
                    "must": [
                        {"key": "page_index", "range": {"gte": "2024-01-01T00:00:00Z"}}
                    ]
                }
            )
        with self.assertRaises(ValueError):
            build_qdrant_filter(
                {"must": [{"key": "published_at", "match": {"value": 1}, "range": {}}]}
            )

    def test_qdrant_applies_and_and_datetime_boundaries(self):
        with closing(QdrantClient(":memory:")) as client:
            client.create_collection(
                "test",
                vectors_config=models.VectorParams(
                    size=2, distance=models.Distance.COSINE
                ),
            )
            dates = [
                "2023-12-31T23:59:59Z",
                "2024-01-01T00:00:00Z",
                "2024-12-31T23:59:59Z",
                "2025-01-01T00:00:00Z",
            ]
            client.upsert(
                "test",
                points=[
                    models.PointStruct(
                        id=i,
                        vector=[1.0, 0.0],
                        payload={
                            "metadata": {
                                "published_at": date,
                                "page_index": 1 if i != 2 else 2,
                            }
                        },
                    )
                    for i, date in enumerate(dates)
                ],
            )
            query = {
                "must": [
                    {"key": "published_at", "range": {"gte": dates[1], "lt": dates[3]}},
                    {"key": "page_index", "match": {"value": 1}},
                ]
            }
            points = client.query_points(
                "test", query=[1.0, 0.0], query_filter=build_qdrant_filter(query)
            ).points
            self.assertEqual([p.id for p in points], [1])


if __name__ == "__main__":
    unittest.main()
