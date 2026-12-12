import unittest

from old_gsm_tools.safety import AuthorizedOperation


class AuthorizedOperationTests(unittest.TestCase):
    def test_authorized_operation(self):
        operation = AuthorizedOperation("repair", True, True, True)
        self.assertTrue(operation.allowed)

    def test_missing_owner_confirmation(self):
        operation = AuthorizedOperation("repair", True, False, True)
        self.assertFalse(operation.allowed)
        self.assertIn("sahipliği", operation.rejection_reason)

    def test_requires_official_tool(self):
        operation = AuthorizedOperation("repair", True, True, False)
        self.assertFalse(operation.allowed)
        self.assertIn("resmi araç", operation.rejection_reason)


if __name__ == "__main__":
    unittest.main()
