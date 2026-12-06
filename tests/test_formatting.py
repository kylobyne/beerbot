import unittest

from handlers.formatting import format_liters


class FormatLitersTests(unittest.TestCase):
    def test_formats_liters_without_unnecessary_zeroes(self):
        self.assertEqual(format_liters(1), "1")
        self.assertEqual(format_liters(1.2), "1.2")
        self.assertEqual(format_liters(1.236), "1.24")
        self.assertEqual(format_liters(0), "0")


if __name__ == "__main__":
    unittest.main()
