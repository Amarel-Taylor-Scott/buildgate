import unittest

import textutil


class TestTextutil(unittest.TestCase):
    def test_shout(self):
        self.assertEqual(textutil.shout("hey"), "HEY!")

    def test_initials(self):
        self.assertEqual(textutil.initials("ada byron lovelace"), "ABL")

    def test_squeeze(self):
        self.assertEqual(textutil.squeeze("  a   b  c "), "a b c")


if __name__ == "__main__":
    unittest.main()
