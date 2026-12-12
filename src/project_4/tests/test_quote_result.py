import unittest
from decimal import Decimal

from pydantic import ValidationError

from project_4.domain.quote_result import QuoteResult


class TestQuoteResult(unittest.TestCase):
    def setUp(self):
        self.valid_data = {
            "asset": "gold",
            "purity": 18,
            "amount": Decimal("15000000.50"),
            "currency": "IRR",
            "unit": "gram",
            "market": "Iran",
            "source_url": "https://example.com/gold",
            "retrieval_timestamp": "2026-12-12T10:30:00+03:30",
            "source_update_timestamp": "2026-12-12T10:25:00+03:30",
            "mode": "live",
            "parse_status": "success",
        }

    def test_valid_quote_result(self):
        quote = QuoteResult(**self.valid_data)

        self.assertEqual(quote.asset, "gold")
        self.assertEqual(quote.purity, 18)
        self.assertEqual(quote.amount, Decimal("15000000.50"))
        self.assertEqual(quote.currency, "IRR")
        self.assertEqual(quote.mode, "live")
        self.assertEqual(quote.parse_status, "success")

    def test_amount_is_decimal(self):
        quote = QuoteResult(**self.valid_data)

        self.assertIsInstance(quote.amount, Decimal)

    def test_valid_fixture_mode(self):
        data = self.valid_data.copy()
        data["mode"] = "fixture"

        quote = QuoteResult(**data)

        self.assertEqual(quote.mode, "fixture")

    def test_optional_fields_can_be_none(self):
        data = self.valid_data.copy()
        data["purity"] = None
        data["source_update_timestamp"] = None

        quote = QuoteResult(**data)

        self.assertIsNone(quote.purity)
        self.assertIsNone(quote.source_update_timestamp)

    def test_missing_data_without_amount(self):
        data = self.valid_data.copy()
        data.update(
            amount=None,
            parse_status="missing_data",
        )

        quote = QuoteResult(**data)

        self.assertIsNone(quote.amount)
        self.assertEqual(quote.parse_status, "missing_data")

    def test_ambiguous_result_without_amount(self):
        data = self.valid_data.copy()
        data.update(
            amount=None,
            currency=None,
            unit=None,
            parse_status="ambiguous",
        )

        quote = QuoteResult(**data)

        self.assertIsNone(quote.amount)
        self.assertEqual(quote.parse_status, "ambiguous")

    def test_success_without_amount(self):
        data = self.valid_data.copy()
        data["amount"] = None

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_success_without_currency(self):
        data = self.valid_data.copy()
        data["currency"] = None

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_success_without_unit(self):
        data = self.valid_data.copy()
        data["unit"] = None

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_failure_with_amount(self):
        data = self.valid_data.copy()
        data.update(
            amount=Decimal("1000"),
            parse_status="missing_data",
        )

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_invalid_mode(self):
        data = self.valid_data.copy()
        data["mode"] = "database"

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_invalid_parse_status(self):
        data = self.valid_data.copy()
        data["parse_status"] = "sucess"

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_zero_amount(self):
        data = self.valid_data.copy()
        data["amount"] = Decimal("0")

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_negative_amount(self):
        data = self.valid_data.copy()
        data["amount"] = Decimal("-100")

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_invalid_purity_below_range(self):
        data = self.valid_data.copy()
        data["purity"] = 0

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_invalid_purity_above_range(self):
        data = self.valid_data.copy()
        data["purity"] = 25

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_empty_asset(self):
        data = self.valid_data.copy()
        data["asset"] = ""

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_whitespace_only_market(self):
        data = self.valid_data.copy()
        data["market"] = "   "

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_valid_url(self):
        quote = QuoteResult(**self.valid_data)

        self.assertEqual(
            str(quote.source_url),
            "https://example.com/gold",
        )

    def test_invalid_url(self):
        data = self.valid_data.copy()
        data["source_url"] = "not-a-url"

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_timestamp_without_timezone(self):
        data = self.valid_data.copy()
        data["retrieval_timestamp"] = "2026-12-12T10:30:00"

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_source_timestamp_without_timezone(self):
        data = self.valid_data.copy()
        data["source_update_timestamp"] = "2026-12-12T10:25:00"

        with self.assertRaises(ValidationError):
            QuoteResult(**data)

    def test_source_timestamp_later_than_retrieval(self):
        data = self.valid_data.copy()
        data["source_update_timestamp"] = "2026-12-12T11:00:00+03:30"

        with self.assertRaises(ValidationError):
            QuoteResult(**data)


if __name__ == "__main__":
    unittest.main()
