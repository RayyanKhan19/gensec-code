import unittest
from hw6.app import MAX_PASSWORD_LENGTH, evaluate_password, run_demo


class TestPasswordStrengthChecker(unittest.TestCase):
    def test_empty_input(self) -> None:
        res = evaluate_password("")
        self.assertTrue(res["is_valid"])
        self.assertEqual(res["rating"], "Very Weak")
        self.assertIn("Password is empty. Please enter a password.", res["feedback"])

    def test_weak_examples(self) -> None:
        # Common password
        res_common = evaluate_password("123456")
        self.assertTrue(res_common["is_valid"])
        self.assertIn(res_common["rating"], ["Very Weak", "Weak"])

        # Short password
        res_short = evaluate_password("abc")
        self.assertTrue(res_short["is_valid"])
        self.assertIn(res_short["rating"], ["Very Weak", "Weak"])

    def test_stronger_examples(self) -> None:
        res = evaluate_password("K9#mQ!vL8$pW2@zN")
        self.assertTrue(res["is_valid"])
        self.assertIn(res["rating"], ["Strong", "Very Strong"])

    def test_unicode_passwords(self) -> None:
        res = evaluate_password("P@sswørd⚡2025!")
        self.assertTrue(res["is_valid"])
        self.assertIn(res["rating"], ["Moderate", "Strong", "Very Strong"])

    def test_repeated_characters(self) -> None:
        res = evaluate_password("aaaaaAAAAA11111!!!!!")
        self.assertTrue(res["is_valid"])
        feedback_str = " ".join(res["feedback"])
        self.assertIn("repeated 4 or more times", feedback_str)

    def test_length_limit_exceeded(self) -> None:
        long_password = "a" * (MAX_PASSWORD_LENGTH + 1)
        res = evaluate_password(long_password)
        self.assertFalse(res["is_valid"])
        self.assertEqual(res["rating"], "Invalid")
        self.assertIn("exceeds maximum allowed length", res["error"])

    def test_length_limit_boundary(self) -> None:
        valid_long = "a" * MAX_PASSWORD_LENGTH
        res = evaluate_password(valid_long)
        self.assertTrue(res["is_valid"])
        self.assertNotEqual(res["rating"], "Invalid")

    def test_demo_execution(self) -> None:
        # Verify run_demo executes without raising exceptions
        try:
            run_demo()
        except Exception as e:
            self.fail(f"run_demo() raised exception: {e}")


if __name__ == "__main__":
    unittest.main()
