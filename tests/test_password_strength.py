"""Tests for password strength validation."""

import pytest

from mtcg_common.security.password_strength import (
    PasswordStrength,
    calculate_entropy,
    contains_email_part,
    detect_patterns,
    get_error_message,
    get_password_strength,
    is_common_password,
    validate_password,
)


class TestIsCommonPassword:
    """Test common password detection."""

    def test_top_common_passwords(self):
        """Test detection of top common passwords."""
        common = [
            "password", "__REDACTADO_PASSWORDS__", "__REDACTADO_PASSWORDS__", "__REDACTADO_TOKEN__", "monkey",
            "1234567", "letmein", "trustno1", "dragon", "baseball",
            "admin", "welcome", "login", "pass", "test",
        ]
        for pwd in common:
            assert is_common_password(pwd), f"Should detect common password: {pwd}"

    def test_case_insensitive(self):
        """Test that common password detection is case-insensitive."""
        assert is_common_password("PASSWORD")
        assert is_common_password("Password")
        assert is_common_password("PaSSwOrD")

    def test_strong_passwords_not_common(self):
        """Test that strong passwords are not flagged as common."""
        strong = [
            "Tr0ub4dor&3", "CorrectHorseBatteryStaple", "xK9#mP2$vL5@nQ8!",
            "my-secure-pwd-2024-xyz", "Ea7syR@nd0m!P@ss",
        ]
        for pwd in strong:
            assert not is_common_password(pwd), f"Should not flag as common: {pwd}"

    def test_password1_variations(self):
        """Test detection of password1 variations."""
        assert is_common_password("password1")
        assert is_common_password("Password1")
        assert is_common_password("PASSWORD1")


class TestCalculateEntropy:
    """Test entropy calculation."""

    def test_high_entropy(self):
        """Test passwords with high entropy."""
        high_entropy = [
            ("Tr0ub4dor&3", 80),  # Mixed case, numbers, symbols
            ("CorrectHorseBatteryStaple", 100),  # Long passphrase
            ("xK9#mP2$vL5@nQ8!", 100),  # Complex with symbols
        ]
        for pwd, min_expected in high_entropy:
            entropy = calculate_entropy(pwd)
            assert entropy >= min_expected, f"{pwd} has low entropy: {entropy}"

    def test_low_entropy(self):
        """Test passwords with low entropy."""
        low_entropy = [
            ("password", 40),  # Only __REDACTADO_PASSWORDS__
            ("12345678", 30),  # Only digits
            ("PASSWORD", 40),  # Only uppercase
        ]
        for pwd, max_expected in low_entropy:
            entropy = calculate_entropy(pwd)
            assert entropy < max_expected, f"{pwd} has high entropy: {entropy}"

    def test_empty_password(self):
        """Test that empty password has zero entropy."""
        assert calculate_entropy("") == 0.0

    def test_single_char(self):
        """Test entropy of single character."""
        entropy = calculate_entropy("a")
        # log2(26) ≈ 4.7
        assert 4 < entropy < 5


class TestDetectPatterns:
    """Test pattern detection."""

    def test_keyboard_patterns(self):
        """Test detection of keyboard patterns."""
        keyboard = [
            "__REDACTADO_PASSWORDS__", "asdfgh", "zxcvbn",
            "1qaz2wsx", "qazwsx",
        ]
        for pwd in keyboard:
            patterns = detect_patterns(pwd)
            assert "keyboard_pattern" in patterns, f"Should detect keyboard pattern in: {pwd}"

    def test_sequential_patterns(self):
        """Test detection of sequential patterns."""
        sequential = [
            "abcdef", "__REDACTADO_PASSWORDS__", "cdefgh",
            "qwert", "asdfg",
        ]
        for pwd in sequential:
            patterns = detect_patterns(pwd)
            assert "sequential_pattern" in patterns, f"Should detect sequential pattern in: {pwd}"

    def test_repeated_characters(self):
        """Test detection of repeated characters."""
        repeated = [
            "aaa123", "passworddd", "11111",
            "abcuuu", "test@@@",
        ]
        for pwd in repeated:
            patterns = detect_patterns(pwd)
            assert "repeated_characters" in patterns, f"Should detect repeated chars in: {pwd}"

    def test_numbers_only(self):
        """Test detection of numbers-only passwords."""
        patterns = detect_patterns("12345678")
        assert "numbers_only" in patterns

    def test_letters_only(self):
        """Test detection of letters-only passwords."""
        patterns = detect_patterns("abcdefgh")
        assert "letters_only" in patterns

    def test_no_patterns(self):
        """Test password with no obvious patterns."""
        patterns = detect_patterns("Tr0ub4dor&3")
        # Should not have any of the pattern flags
        assert "keyboard_pattern" not in patterns
        assert "sequential_pattern" not in patterns
        assert "repeated_characters" not in patterns
        assert "numbers_only" not in patterns
        assert "letters_only" not in patterns


class TestContainsEmailPart:
    """Test email part detection in passwords."""

    def test_contains_username(self):
        """Test detection of username in password."""
        email = "john.doe@example.com"
        assert contains_email_part("john123", email)
        assert contains_email_part("DOEpass", email)

    def test_contains_domain(self):
        """Test detection of domain in password (should not trigger)."""
        # Only checks the local part (before @)
        email = "john@example.com"
        assert not contains_email_part("examplepass", email)
        assert not contains_email_part("com123", email)

    def test_short_parts_not_detected(self):
        """Test that __REDACTADO_INTERNAL_API_SECRET__ email parts are not detected."""
        email = "jo@example.com"  # "jo" is only 2 chars
        assert not contains_email_part("john123", email)

    def test_no_email(self):
        """Test with no email provided."""
        assert not contains_email_part("john123", None)
        assert not contains_email_part("john123", "")


class TestValidatePassword:
    """Test comprehensive password validation."""

    def test_strong_password_valid(self):
        """Test that strong passwords pass validation."""
        strong = [
            "Tr0ub4dor&3",
            "CorrectHorseBatteryStaple",
            "xK9#mP2$vL5@nQ8!",
        ]
        for pwd in strong:
            is_valid, errors = validate_password(pwd)
            assert is_valid, f"Strong password should be valid: {pwd}, errors: {errors}"
            assert len(errors) == 0

    def test_common_password_rejected(self):
        """Test that common passwords are rejected."""
        common = ["password", "__REDACTADO_PASSWORDS__", "__REDACTADO_PASSWORDS__", "admin"]
        for pwd in common:
            is_valid, errors = validate_password(pwd)
            assert not is_valid, f"Common password should be rejected: {pwd}"
            assert "common_password" in errors

    def test_short_password_rejected(self):
        """Test that __REDACTADO_INTERNAL_API_SECRET__ passwords are rejected."""
        is_valid, errors = validate_password("Short1", min_length=8)
        assert not is_valid
        assert "too_short" in errors

    def test_missing_uppercase_rejected(self):
        """Test that passwords without uppercase are rejected."""
        is_valid, errors = validate_password("lowercase123")
        assert not is_valid
        assert "missing_uppercase" in errors

    def test_missing_lowercase_rejected(self):
        """Test that passwords without __REDACTADO_PASSWORDS__ are rejected."""
        is_valid, errors = validate_password("UPPERCASE123")
        assert not is_valid
        assert "missing_lowercase" in errors

    def test_missing_digit_rejected(self):
        """Test that passwords without digits are rejected."""
        is_valid, errors = validate_password("NoDigitsHere")
        assert not is_valid
        assert "missing_digit" in errors

    def test_keyboard_pattern_rejected(self):
        """Test that keyboard patterns are rejected."""
        is_valid, errors = validate_password("qwerty123A")
        assert not is_valid
        assert "keyboard_pattern" in errors

    def test_sequential_pattern_rejected(self):
        """Test that sequential patterns are rejected."""
        is_valid, errors = validate_password("abc123DEF")
        assert not is_valid
        assert "sequential_pattern" in errors

    def test_email_in_password_rejected(self):
        """Test that passwords containing email parts are rejected."""
        is_valid, errors = validate_password("john123PASS", email="john.doe@example.com")
        assert not is_valid
        assert "contains_email" in errors

    def test_repeated_chars_rejected(self):
        """Test that passwords with repeated chars are rejected."""
        is_valid, errors = validate_password("passworddd123A")
        assert not is_valid
        assert "repeated_characters" in errors

    def test_numbers_only_rejected(self):
        """Test that numbers-only passwords are rejected."""
        is_valid, errors = validate_password("1234567890")
        assert not is_valid
        assert "numbers_only" in errors

    def test_letters_only_rejected(self):
        """Test that letters-only passwords are rejected."""
        is_valid, errors = validate_password("abcdefgh")
        assert not is_valid
        assert "letters_only" in errors

    def test_custom_min_length(self):
        """Test validation with custom minimum length."""
        is_valid, errors = validate_password("Short1A", min_length=10)
        assert not is_valid
        assert "too_short" in errors

    def test_custom_min_entropy(self):
        """Test validation with custom minimum entropy."""
        is_valid, errors = validate_password("Simple1", min_entropy=60)
        assert not is_valid
        assert "too_weak" in errors

    def test_disable_common_check(self):
        """Test validation with common password check disabled."""
        is_valid, errors = validate_password("password", check_common=False)
        # Should still fail due to other checks, but not common_password
        assert "common_password" not in errors

    def test_disable_pattern_check(self):
        """Test validation with pattern check disabled."""
        is_valid, errors = validate_password("qwerty123A", check_patterns=False)
        # Should still fail due to other checks
        # But keyboard_pattern should not be in errors
        assert "keyboard_pattern" not in errors


class TestGetPasswordStrength:
    """Test password strength rating."""

    def test_common_password_very_weak(self):
        """Test that common passwords are rated as very __REDACTADO_PASSWORD__."""
        strength, entropy = get_password_strength("password")
        assert strength == PasswordStrength.VERY_WEAK

    def test_very_weak_rating(self):
        """Test very __REDACTADO_PASSWORD__ password rating."""
        strength, entropy = get_password_strength("__REDACTADO_TOKEN__")
        assert strength == PasswordStrength.VERY_WEAK
        assert entropy < 28

    def test_weak_rating(self):
        """Test __REDACTADO_PASSWORD__ password rating."""
        strength, entropy = get_password_strength("abc12345")
        assert strength == PasswordStrength.WEAK
        assert 28 <= entropy < 36

    def test_moderate_rating(self):
        """Test moderate password rating."""
        strength, entropy = get_password_strength("__REDACTADO_PASSWORD__")
        assert strength == PasswordStrength.MODERATE
        assert 36 <= entropy < 60

    def test_strong_rating(self):
        """Test strong password rating."""
        strength, entropy = get_password_strength("__REDACTADO_PASSWORD__!!")
        assert strength == PasswordStrength.STRONG
        assert 60 <= entropy < 80

    def test_very_strong_rating(self):
        """Test very strong password rating."""
        strength, entropy = get_password_strength("MyV3ry$tr0ng!P@ssw0rd")
        assert strength == PasswordStrength.VERY_STRONG
        assert entropy >= 80


class TestGetErrorMessage:
    """Test error message generation."""

    def test_all_error_codes(self):
        """Test that all error codes have messages."""
        error_codes = [
            "too_short", "too_weak", "common_password", "keyboard_pattern",
            "sequential_pattern", "repeated_characters", "numbers_only",
            "letters_only", "missing_uppercase", "missing_lowercase",
            "missing_digit", "contains_email",
        ]
        for code in error_codes:
            msg = get_error_message(code)
            assert msg, f"No message for error code: {code}"
            assert isinstance(msg, str)
            assert len(msg) > 0

    def test_unknown_error_code(self):
        """Test handling of unknown error codes."""
        msg = get_error_message("unknown_code")
        assert msg == "Invalid password"


class TestIntegration:
    """Integration tests with real-world scenarios."""

    def test_user_tries_common_passwords(self):
        """Test user attempting to use common passwords."""
        passwords = ["password", "__REDACTADO_PASSWORDS__", "__REDACTADO_PASSWORDS__"]
        for pwd in passwords:
            is_valid, errors = validate_password(pwd)
            assert not is_valid, f"Common password {pwd} should be rejected"
            assert "common_password" in errors

    def test_user_creates_strong_password(self):
        """Test user creating a strong password."""
        password = "__REDACTADO_PASSWORD__!"
        is_valid, errors = validate_password(password)
        assert is_valid, f"Strong password should be valid: {errors}"

    def test_user_creates_passphrase(self):
        """Test user creating a passphrase."""
        password = "__REDACTADO_PASSWORD__"
        is_valid, errors = validate_password(password)
        # This is actually quite strong (long, multiple words)
        # But has no digits or special chars
        # So should fail "missing_digit" check
        assert not is_valid
        assert "missing_digit" in errors

    def test_user_includes_email_in_password(self):
        """Test user including part of email in password."""
        email = "john.doe@example.com"
        password = "__REDACTADO_PASSWORD__"
        is_valid, errors = validate_password(password, email=email)
        assert not is_valid
        assert "contains_email" in errors

    def test_minimum_viable_password(self):
        """Test minimum viable password that passes all checks."""
        password = "__REDACTADO_PASSWORD__"  # 8 chars, upper, lower, digit, no patterns
        is_valid, errors = validate_password(password, min_length=8)
        assert is_valid, f"Minimum password should be valid: {errors}"

    def test_password_with_special_chars(self):
        """Test password with special characters."""
        password = "__REDACTADO_PASSWORD__!"
        is_valid, errors = validate_password(password)
        assert is_valid, f"Password with special chars should be valid: {errors}"
