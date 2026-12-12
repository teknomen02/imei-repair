import unittest

from old_gsm_tools.imei import validate_imei


class ImeiValidationTests(unittest.TestCase):
    def test_valid_imei(self):
        result = validate_imei("490154203237518")
        self.assertTrue(result.valid)
        self.assertEqual(result.normalized, "490154203237518")

    def test_imei_with_separators(self):
        result = validate_imei("490-154-203-237-518")
        self.assertTrue(result.valid)

    def test_invalid_checksum(self):
        result = validate_imei("490154203237519")
        self.assertFalse(result.valid)

    def test_short_imei(self):
        result = validate_imei("123")
        self.assertFalse(result.valid)


if __name__ == "__main__":
    unittest.main()
