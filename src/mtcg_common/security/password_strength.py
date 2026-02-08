"""Password strength validation for user security.

Provides validation for password strength including:
- Common password detection
- Entropy checking
- Pattern detection (sequences, repetitions)
- Dictionary word detection

Helps prevent users from choosing __REDACTADO_PASSWORD__ passwords that are vulnerable to:
- Dictionary attacks
- Brute force attacks
- Credential stuffing
"""

import math
import re
import string
from typing import Literal

# Common passwords that should NEVER be allowed
# Source: Top passwords from data breaches (SecLists, haveibeenpwned)
COMMON_PASSWORDS = {
    # Top 100 most common passwords
    "password", "__REDACTADO_PASSWORDS__", "12345678", "__REDACTADO_PASSWORDS__", "__REDACTADO_TOKEN__", "monkey", "1234567",
    "letmein", "trustno1", "dragon", "baseball", "111111", "iloveyou", "master",
    "sunshine", "ashley", "bailey", "passw0rd", "shadow", "123123", "654321",
    "superman", "qazwsx", "michael", "football", "1234567890", "jordan", "harley",
    "ranger", "iwantyou", "dallas", "__REDACTADO_PASSWORDS__", "amanda", "fuckyou", "password1",
    "joshua", "access", "lol123", "1990", "2010", "2011", "2012", "2013", "2014",
    "2015", "2016", "2017", "2018", "2019", "2020", "2021", "2022", "2023",
    "2024", "admin", "welcome", "login", "starwars", "__REDACTADO_PASSWORD__", "1q2w3e4r",
    "qwerty123", "qwertyuiop", "123qwe", "qazwsxedc", "123abc", "test123",
    "__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__", "user", "administrator", "root", "toor", "pass", "test",
    # Common patterns
    "aaaaaaaa", "11111111", "00000000", "abcd1234", "1234abcd",
    # Keyboard patterns
    "qwertyuiop", "asdfghjkl", "zxcvbnm", "1qaz2wsx", "zaq12wsx",
    # Names (common)
    "jennifer", "matthew", "daniel", "chelsea", "nicholas", "samantha",
    "justin", "amber", "heather", "taylor", "stephanie", "jessica",
    # Sports terms
    "soccer", "hockey", "baseball", "football", "basketball",
    # Tech terms
    "computer", "internet", "windows", "microsoft", "oracle",
    # Simple variations
    "passw0rd", "p@ssword", "p@ssw0rd", "password!", "__REDACTADO_PASSWORDS__!",
    "Password1", "Password123", "Admin123", "Welcome1",
}

# Common keyboard patterns
KEYBOARD_PATTERNS = [
    "qwertyuiop", "asdfghjkl", "zxcvbnm",  # Rows
    "qwertyuiop[]\\", "asdfghjkl;'", "zxcvbnm,./",  # Rows with symbols
    "1234567890", "0987654321",  # Number row
    "1qaz", "2wsx", "3edc", "4rfv", "5tgb", "6yhn", "7ujm", "8ik,", "9ol.", "0p;/",
    "qazwsx", "wsxedc", "edcrfv", "rfvtgb", "tgbyhn", "yhnujm", "ujmik,",
    "qazwsxedc", "1qaz2wsx", "zaq12wsx",
]

# Sequential patterns (keyboard and number sequences)
SEQUENTIAL_PATTERNS = [
    "abc", "bcd", "cde", "def", "efg", "fgh", "ghi", "hij", "ijk", "jkl",
    "klm", "lmn", "mno", "nop", "opq", "pqr", "qrs", "rst", "stu", "tuv",
    "uvw", "vwx", "wxy", "xyz",
    "123", "234", "345", "456", "567", "678", "789", "890", "012",
    "qwe", "wer", "ert", "rty", "tyu", "yui", "uio", "iop",
    "asd", "sdf", "dfg", "fgh", "ghj", "hjk", "jkl",
    "zxc", "xcv", "cvb", "vbn", "bnm",
]


class PasswordStrength:
    """Password strength levels."""

    VERY_WEAK = "very_weak"
    WEAK = "__REDACTADO_PASSWORD__"
    MODERATE = "moderate"
    STRONG = "strong"
    VERY_STRONG = "very_strong"


class PasswordValidationError(Exception):
    """Exception raised when password validation fails."""

    def __init__(self, message: str, code: str = "password_validation_error") -> None:
        """Initialize password validation error.

        Args:
            message: Error message
            code: Error code for client handling
        """
        self.message = message
        self.code = code
        super().__init__(message)


def calculate_entropy(password: str) -> float:
    """Calculate the entropy of a password in bits.

    Higher entropy means stronger password.

    Args:
        password: Password to analyze

    Returns:
        Entropy in bits (higher is better)
    """
    if not password:
        return 0.0

    # Calculate character set size
    charset_size = 0
    if any(c.islower() for c in password):
        charset_size += 26
    if any(c.isupper() for c in password):
        charset_size += 26
    if any(c.isdigit() for c in password):
        charset_size += 10
    if any(c in string.punctuation for c in password):
        charset_size += 32

    if charset_size == 0:
        return 0.0

    # Entropy = length * log2(charset_size)
    return len(password) * math.log2(charset_size)


def detect_patterns(password: str) -> list[str]:
    """Detect common patterns in password.

    Args:
        password: Password to check

    Returns:
        List of detected pattern names
    """
    detected = []
    pwd_lower = password.lower()

    # Check for keyboard patterns
    for pattern in KEYBOARD_PATTERNS:
        if pattern in pwd_lower or pattern[::-1] in pwd_lower:
            detected.append("keyboard_pattern")
            break

    # Check for sequential patterns
    for pattern in SEQUENTIAL_PATTERNS:
        if pattern in pwd_lower or pattern[::-1] in pwd_lower:
            detected.append("sequential_pattern")
            break

    # Check for repeated characters
    if re.search(r"(.)\1{2,}", password):  # Same char 3+ times
        detected.append("repeated_characters")

    # Check for number-only
    if password.isdigit():
        detected.append("numbers_only")

    # Check for letters-only
    if password.isalpha():
        detected.append("letters_only")

    return detected


def is_common_password(password: str) -> bool:
    """Check if password is in the list of common passwords.

    Args:
        password: Password to check

    Returns:
        True if password is common
    """
    return password.lower() in COMMON_PASSWORDS


def contains_email_part(password: str, email: str | None = None) -> bool:
    """Check if password contains part of the email address.

    Args:
        password: Password to check
        email: User's email address

    Returns:
        True if password contains email parts
    """
    if not email:
        return False

    email_parts = email.split("@")[0].split(".")
    pwd_lower = password.lower()

    for part in email_parts:
        if len(part) >= 3 and part in pwd_lower:
            return True

    return False


def validate_password(
    password: str,
    email: str | None = None,
    min_length: int = 8,
    min_entropy: float = 40.0,
    check_common: bool = True,
    check_patterns: bool = True,
) -> tuple[bool, list[str]]:
    """Validate password strength.

    Args:
        password: Password to validate
        email: User's email (to check for inclusion)
        min_length: Minimum password length
        min_entropy: Minimum entropy in bits
        check_common: Check against common passwords
        check_patterns: Check for common patterns

    Returns:
        Tuple of (is_valid, list_of_errors)

    Errors:
        - "too_short": Password is shorter than min_length
        - "too_weak": Password has insufficient entropy
        - "common_password": Password is in common passwords list
        - "keyboard_pattern": Contains keyboard pattern
        - "sequential_pattern": Contains sequential pattern
        - "repeated_characters": Contains repeated characters
        - "numbers_only": Contains only numbers
        - "letters_only": Contains only letters
        - "missing_uppercase": No uppercase letters
        - "missing_lowercase": No __REDACTADO_PASSWORDS__ letters
        - "missing_digit": No digits
        - "contains_email": Contains part of email address
    """
    errors = []

    # Length check
    if len(password) < min_length:
        errors.append("too_short")

    # Character variety checks
    if not any(c.isupper() for c in password):
        errors.append("missing_uppercase")
    if not any(c.islower() for c in password):
        errors.append("missing_lowercase")
    if not any(c.isdigit() for c in password):
        errors.append("missing_digit")

    # Entropy check
    entropy = calculate_entropy(password)
    if entropy < min_entropy:
        errors.append("too_weak")

    # Common password check
    if check_common and is_common_password(password):
        errors.append("common_password")

    # Pattern detection
    if check_patterns:
        patterns = detect_patterns(password)
        if "keyboard_pattern" in patterns:
            errors.append("keyboard_pattern")
        if "sequential_pattern" in patterns:
            errors.append("sequential_pattern")
        if "repeated_characters" in patterns:
            errors.append("repeated_characters")
        if "numbers_only" in patterns:
            errors.append("numbers_only")
        if "letters_only" in patterns:
            errors.append("letters_only")

    # Email part check
    if contains_email_part(password, email):
        errors.append("contains_email")

    return len(errors) == 0, errors


def get_password_strength(password: str) -> tuple[Literal[PasswordStrength.VERY_WEAK, PasswordStrength.WEAK, PasswordStrength.MODERATE, PasswordStrength.STRONG, PasswordStrength.VERY_STRONG], float]:
    """Get password strength rating.

    Args:
        password: Password to analyze

    Returns:
        Tuple of (strength_level, entropy_bits)
    """
    entropy = calculate_entropy(password)

    if is_common_password(password):
        return PasswordStrength.VERY_WEAK, entropy

    if entropy < 28:
        return PasswordStrength.VERY_WEAK, entropy
    elif entropy < 36:
        return PasswordStrength.WEAK, entropy
    elif entropy < 60:
        return PasswordStrength.MODERATE, entropy
    elif entropy < 80:
        return PasswordStrength.STRONG, entropy
    else:
        return PasswordStrength.VERY_STRONG, entropy


def get_error_message(error_code: str) -> str:
    """Get user-friendly error message for error code.

    Args:
        error_code: Error code from validate_password

    Returns:
        User-friendly error message
    """
    messages = {
        "too_short": "Password must be at least 8 characters long",
        "too_weak": "Password is too __REDACTADO_PASSWORD__. Please use a more complex password",
        "common_password": "__REDACTADO_COMMON_PASSWORD__",
        "keyboard_pattern": "Password contains keyboard patterns (e.g., __REDACTADO_PASSWORDS__)",
        "sequential_pattern": "Password contains sequential patterns (e.g., abc, 123)",
        "repeated_characters": "Password contains repeated characters (e.g., aaa)",
        "numbers_only": "Password cannot contain only numbers",
        "letters_only": "Password cannot contain only letters",
        "missing_uppercase": "Password must contain at least one uppercase letter",
        "missing_lowercase": "Password must contain at least one __REDACTADO_PASSWORDS__ letter",
        "missing_digit": "Password must contain at least one digit",
        "contains_email": "Password cannot contain part of your email address",
    }
    return messages.get(error_code, "Invalid password")


__all__ = [
    "PasswordStrength",
    "PasswordValidationError",
    "calculate_entropy",
    "detect_patterns",
    "is_common_password",
    "contains_email_part",
    "validate_password",
    "get_password_strength",
    "get_error_message",
]
