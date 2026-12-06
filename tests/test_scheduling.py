    import unittest
from datetime import date

from scheduling import collection_date


class CollectionDateTests(unittest.TestCase):
    def test_november_publication_is_exactly_thirty_calendar_days_later(self):
        self.assertEqual(collection_date(date(2026, 11, 26)), date(2026, 12, 26))

    def test_month_end_rolls_into_following_month_by_day_count(self):
        self.assertEqual(collection_date(date(2026, 1, 31)), date(2026, 3, 2))

    def test_year_end_rolls_into_following_year(self):
        self.assertEqual(collection_date(date(2026, 12, 15)), date(2027, 1, 14))

    def test_leap_day_is_counted_as_a_calendar_day(self):
        self.assertEqual(collection_date(date(2024, 2, 1)), date(2024, 3, 2))

    def test_zero_days_returns_publication_date(self):
        self.assertEqual(collection_date(date(2026, 11, 26), 0), date(2026, 11, 26))

    def test_negative_days_are_rejected(self):
        with self.assertRaises(ValueError):
            collection_date(date(2026, 11, 26), -1)


if __name__ == "__main__":
    unittest.main()
