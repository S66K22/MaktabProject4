import unittest

from pydantic import ValidationError

from project_4.domain.rate_request import RateRequest


class TestRateRequest(unittest.TestCase):
    def test_valid_request(self):
        request = RateRequest(
            asset="gold",
            purity=18,
            market="Iran",
        )

        self.assertEqual(request.asset, "gold")
        self.assertEqual(request.purity, 18)
        self.assertEqual(request.market, "Iran")

    def test_optional_purity(self):
        request = RateRequest(
            asset="currency",
            market="Iran",
        )

        self.assertIsNone(request.purity)

    def test_invalid_purity_below_range(self):
        with self.assertRaises(ValidationError):
            RateRequest(
                asset="gold",
                purity=0,
                market="Iran",
            )

    def test_invalid_purity_above_range(self):
        with self.assertRaises(ValidationError):
            RateRequest(
                asset="gold",
                purity=25,
                market="Iran",
            )

    def test_empty_asset(self):
        with self.assertRaises(ValidationError):
            RateRequest(
                asset="",
                purity=18,
                market="Iran",
            )

    def test_whitespace_only_market(self):
        with self.assertRaises(ValidationError):
            RateRequest(
                asset="gold",
                purity=18,
                market="   ",
            )


if __name__ == "__main__":
    unittest.main()
