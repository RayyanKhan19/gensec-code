import argparse
import getpass
import re
import sys

COMMON_PASSWORDS = {
    "12456",
    "123456",
    "123456789",
    "12345678",
    "12345",
    "1234567",
    "password",
    "1234567890",
    "qwerty",
    "iloveyou",
    "111111",
    "abc123",
    "secret",
    "admin",
    "welcome",
    "monkey",
    "dragon",
    "letmein",
}

MAX_PASSWORD_LENGTH = 1024


def evaluate_password(password: str) -> dict:
    """Evaluate password strength based on length, character variety, common passwords, and repetition.

    Returns a dictionary containing:
      - 'rating': Approximate strength rating string.
      - 'feedback': List of strings with helpful feedback.
      - 'is_valid': Boolean indicating if the input was acceptable (e.g. <= 1024 length).
      - 'error': Optional error message string if invalid.
    """
    if len(password) > MAX_PASSWORD_LENGTH:
        return {
            "rating": "Invalid",
            "feedback": [],
            "is_valid": False,
            "error": f"Password exceeds maximum allowed length of {MAX_PASSWORD_LENGTH} characters.",
        }

    feedback = []

    if not password:
        return {
            "rating": "Very Weak",
            "feedback": ["Password is empty. Please enter a password."],
            "is_valid": True,
            "error": None,
        }

    score = 0
    length = len(password)

    # 1. Length evaluation
    if length < 8:
        feedback.append("Password is very short. Aim for at least 12 to 16 characters.")
        score += 1
    elif length < 12:
        feedback.append("Password length is acceptable, but longer passwords (16+ chars) offer better security.")
        score += 2
    elif length < 16:
        score += 3
    else:
        score += 4

    # 2. Common password check
    if password.lower() in COMMON_PASSWORDS:
        feedback.append("This is a frequently used common password. Avoid easily guessable phrases.")
        score -= 2

    # 3. Character variety check
    has_lower = bool(re.search(r"[a-z]", password))
    has_upper = bool(re.search(r"[A-Z]", password))
    has_digit = bool(re.search(r"\d", password))
    # Special character: non-alphanumeric or punctuation/symbol
    has_special = bool(re.search(r"[^\w\s]|_", password))

    types_count = sum([has_lower, has_upper, has_digit, has_special])
    if types_count == 1:
        feedback.append("Contains only one type of character. Mix uppercase, lowercase, numbers, and symbols.")
    elif types_count == 2:
        feedback.append("Contains 2 types of characters. Adding numbers or special characters will improve strength.")
    elif types_count >= 3:
        score += 1

    if not has_lower and not has_upper:
        feedback.append("Add letters (both uppercase and lowercase).")
    elif not has_lower:
        feedback.append("Add lowercase letters.")
    elif not has_upper:
        feedback.append("Add uppercase letters.")

    if not has_digit:
        feedback.append("Add at least one number.")
    if not has_special:
        feedback.append("Add at least one special symbol (e.g., !@#$%^&*).")

    # 4. Repetition & Pattern checks
    # Check for excessive character repetition (e.g., "aaaaa" or "11111")
    if re.search(r"(.)\1{3,}", password):
        feedback.append("Contains characters repeated 4 or more times in a row. Reduce repetition.")
        score -= 1

    # Check for simple sequential patterns
    if re.search(r"(?:0123|1234|2345|3456|4567|5678|6789|abcd|bcde|cdef|qwerty)", password.lower()):
        feedback.append("Contains simple sequential patterns (e.g., '1234', 'abcd', 'qwerty').")
        score -= 1

    # Clamp score between 0 and 5
    final_score = max(0, min(5, score))

    ratings_map = {
        0: "Very Weak",
        1: "Very Weak",
        2: "Weak",
        3: "Moderate",
        4: "Strong",
        5: "Very Strong",
    }

    rating = ratings_map[final_score]

    if not feedback and rating in ("Strong", "Very Strong"):
        feedback.append("Good job! Your password meets variety and length recommendations.")

    return {
        "rating": rating,
        "feedback": feedback,
        "is_valid": True,
        "error": None,
    }


def print_evaluation(result: dict) -> None:
    """Display the approximate strength rating and feedback without revealing the password."""
    if not result["is_valid"]:
        print(f"\nError: {result['error']}", file=sys.stderr)
        return

    print(f"\nApproximate Strength Rating: {result['rating']}")
    print("Note: Ratings are approximate recommendations and do not guarantee mathematical entropy or crack resistance.")
    if result["feedback"]:
        print("Feedback / Suggestions:")
        for line in result["feedback"]:
            print(f" - {line}")


def run_demo() -> None:
    """Run demonstration with fictional example passwords."""
    print("=== Demo Mode: Password Strength Checker ===")
    print("Testing clearly labeled fictional example inputs...\n")

    fictional_examples = [
        ("Fictional Example 1 (Common & Short)", "123456"),
        ("Fictional Example 2 (Repeated characters)", "aaaaaaaaAAAA"),
        ("Fictional Example 3 (Moderate complexity)", "Coffee#2024"),
        ("Fictional Example 4 (Strong pass-phrase)", "Correct-Horse-Battery-Staple-99!"),
        ("Fictional Example 5 (Unicode sample)", "P@sswørd⚡2025!"),
    ]

    for label, sample_pwd in fictional_examples:
        print(f"--- {label} ---")
        res = evaluate_password(sample_pwd)
        print_evaluation(res)
        print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Local Password Strength Checker (Standard Library only)."
    )
    parser.add_argument(
        "--demo", action="store_true", help="Run with labeled fictional example inputs."
    )
    args = parser.parse_args()

    if args.demo:
        run_demo()
        return

    try:
        password = getpass.getpass("Enter password to check: ")
    except (KeyboardInterrupt, EOFError):
        print("\nInput canceled. Exiting.", file=sys.stderr)
        sys.exit(0)

    res = evaluate_password(password)
    print_evaluation(res)


if __name__ == "__main__":
    main()
