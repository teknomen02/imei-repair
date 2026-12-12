import unittest

from old_gsm_tools.commands import parse_user_packages


class UserPackageTests(unittest.TestCase):
    def test_parses_only_valid_user_package_rows(self):
        output = (
            "package:com.example.app\n"
            "package:android\n"
            "invalid row\n"
            "package:com.example.app\n"
            "package:../../unexpected\n"
        )
        self.assertEqual(
            parse_user_packages(output),
            ["com.example.app"],
        )


if __name__ == "__main__":
    unittest.main()
