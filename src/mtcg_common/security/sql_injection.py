"""SQL Injection protection utilities.

Provides utilities for detecting and preventing SQL injection attacks
in user input, including:
- Pattern-based detection of common SQL injection attempts
- Input sanitization for safe database queries
- Validation helpers for common attack patterns

This is a defense-in-depth layer alongside proper ORM usage and parameterized queries.
"""

import re
from typing import Any


class SQLInjectionPatterns:
    """Common SQL injection patterns to detect.

    Patterns include:
    - SQL comments ( -- , /* */ , # )
    - Union-based injection
    - Boolean-based blind injection
    - Time-based blind injection
    - Stacked queries
    - Error-based injection
    """

    # Common SQL injection patterns
    PATTERNS = [
        # SQL comment sequences (specific patterns to avoid false positives)
        r"'--",
        r";--",
        r"/\*.*\*/",
        r"\s#",
        # Union-based injection
        r"\bUNION\s+ALL\s+SELECT\b",
        r"\bUNION\s+SELECT\b",
        # Boolean blind
        r"\bAND\s+\d+\s*=\s*\d+",
        r"\bOR\s+\d+\s*=\s*\d+",
        r"'\s+OR\s+",
        r"'\s+AND\s+",
        # Time-based blind
        r"\bWAITFOR\s+DELAY\b",
        r"\bSLEEP\s*\(",
        r"\bBENCHMARK\s*\(",
        r"\bDBMS_LOCK\.SLEEP\b",
        # Error-based
        r"\bCONVERT\s*\(",
        r"\bCAST\s*\(",
        r"\bEXTRACTVALUE\s*\(",
        r"\bUPDATEXML\s*\(",
        r"\bEXP\s*\(~",
        # Stacked queries
        r";\s*(SELECT|INSERT|UPDATE|DELETE|DROP|ALTER|CREATE)\b",
        r"xp_cmdshell",
        r"sp_executesql",
        # Conditional statements
        r"\bIF\s*\(",
        r"\bCASE\s+WHEN\b",
        # Stored procedures
        r"\bEXEC\s*\(",
        r"\bEXECUTE\s*\(",
        # Hex encoding often used in attacks
        r"0x[0-9a-fA-F]{6,}",
        # Quote bypass attempts
        r"['\"]\s*(OR|AND)\s*['\"][\w\s]*['\"]\s*=\s*['\"]",
        # Alternative for quote bypass
        r"CHAR\s*\(",
        r"CONCAT\s*\(",
        # Information_schema access
        r"\bFROM\s+information_schema\b",
        # MySQL/PostgreSQL specific
        r"\bLOAD_FILE\s*\(",
        r"\bINTO\s+OUTFILE\b",
        r"\bINTO\s+DUMPFILE\b",
        # Subquery injection (more general)
        r"\(SELECT\s+",
        r"\bSUBSTRING\s*\(",
        r"\bLENGTH\s*\(",
        # Logical operators used in injection
        r"\|\|",
        r"&&",
    ]

    # Compiled regex patterns for performance
    _COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE | re.MULTILINE) for p in PATTERNS]

    @classmethod
    def contains_injection(cls, input_string: str) -> bool:
        """Check if input contains SQL injection patterns.

        Args:
            input_string: String to check

        Returns:
            True if injection pattern detected, False otherwise
        """
        if not input_string:
            return False

        for pattern in cls._COMPILED_PATTERNS:
            if pattern.search(input_string):
                return True

        return False

    @classmethod
    def detect_injection_type(cls, input_string: str) -> str | None:
        """Detect the type of SQL injection attempt.

        Args:
            input_string: String to analyze

        Returns:
            Description of injection type or None if no injection detected
        """
        if not input_string:
            return None

        for i, pattern in enumerate(cls._COMPILED_PATTERNS):
            if pattern.search(input_string):
                return cls.PATTERNS[i]

        return None


class InputValidator:
    """Validator for user input to prevent SQL injection.

    Provides validation methods for common input types that might
    be used in database queries.

    Note: This is a defense-in-depth measure. Always use parameterized
    queries or ORM methods for database access.
    """

    # Characters that should never appear in certain input types
    UNSAFE_IN_EMAIL = ["'", ";", "--", "/*", "*/", "\x00", "\n", "\r"]
    UNSAFE_IN_IDENTIFIER = [
        "'",
        ";",
        "--",
        "/*",
        "*/",
        "=",
        " OR ",
        " AND ",
        " UNION ",
        " SELECT ",
        " INSERT ",
        " UPDATE ",
        " DELETE ",
        " DROP ",
        "\x00",
    ]

    @classmethod
    def validate_identifier(cls, identifier: str, max_length: int = 255) -> bool:
        """Validate a database identifier (table name, column name, etc).

        Args:
            identifier: Identifier to validate
            max_length: Maximum allowed length

        Returns:
            True if valid, False otherwise

        Note:
            Identifiers should only contain alphanumeric characters and underscores
        """
        if not identifier or not isinstance(identifier, str):
            return False

        if len(identifier) > max_length:
            return False

        # Check for unsafe patterns
        identifier_upper = identifier.upper()
        for unsafe in cls.UNSAFE_IN_IDENTIFIER:
            if unsafe.upper() in identifier_upper:
                return False

        # Only allow alphanumeric and underscore
        return bool(re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", identifier))

    @classmethod
    def validate_email(cls, email: str) -> bool:
        """Validate an email address for SQL injection attempts.

        Args:
            email: Email address to validate

        Returns:
            True if appears safe, False otherwise

        Note:
            This is a basic safety check. Use EmailStr from pydantic for full validation.
        """
        if not email or not isinstance(email, str):
            return False

        # Check for unsafe characters
        for unsafe in cls.UNSAFE_IN_EMAIL:
            if unsafe in email:
                return False

        # Basic email format check
        email_pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        return bool(re.match(email_pattern, email))

    @classmethod
    def validate_string_input(
        cls, input_string: str, max_length: int = 1000, allow_newlines: bool = False
    ) -> bool:
        """Validate a general string input.

        Args:
            input_string: String to validate
            max_length: Maximum allowed length
            allow_newlines: Whether to allow newline characters

        Returns:
            True if appears safe, False otherwise
        """
        if not isinstance(input_string, str):
            return False

        if len(input_string) > max_length:
            return False

        # Check for null bytes
        if "\x00" in input_string:
            return False

        # Check for newlines if not allowed
        if not allow_newlines and ("\n" in input_string or "\r" in input_string):
            return False

        # Use SQL injection pattern detection
        return not SQLInjectionPatterns.contains_injection(input_string)

    @classmethod
    def sanitize_string(cls, input_string: str, preserve_case: bool = True) -> str:
        """Sanitize a string by removing or escaping dangerous characters.

        Args:
            input_string: String to sanitize
            preserve_case: Whether to preserve character case

        Returns:
            Sanitized string

        Warning:
            Sanitization is NOT a substitute for parameterized queries!
            Always use proper ORM methods or parameterized queries.
        """
        if not isinstance(input_string, str):
            return ""

        # Remove null bytes
        sanitized = input_string.replace("\x00", "")

        # Escape single quotes (double them)
        sanitized = sanitized.replace("'", "''")

        # Remove dangerous comment sequences
        sanitized = re.sub(r"--.*$", "", sanitized, flags=re.MULTILINE)
        sanitized = re.sub(r"/\*.*?\*/", "", sanitized, flags=re.DOTALL)
        sanitized = re.sub(r"#.*$", "", sanitized, flags=re.MULTILINE)

        # Limit length
        return sanitized[:1000]


def validate_query_params(params: dict[str, Any]) -> dict[str, Any]:
    """Validate query parameters for safety.

    Args:
        params: Dictionary of query parameters

    Returns:
        Dictionary with validated parameters

    Raises:
        ValueError: If a parameter value contains SQL injection patterns
    """
    validated = {}

    for key, value in params.items():
        # Skip None values
        if value is None:
            validated[key] = None
            continue

        # Validate parameter name
        if not InputValidator.validate_identifier(key, max_length=100):
            raise ValueError(f"Invalid parameter name: {key}")

        # Validate based on type
        if isinstance(value, str):
            if SQLInjectionPatterns.contains_injection(value):
                raise ValueError(
                    f"Parameter '{key}' contains potential SQL injection: {value[:50]}..."
                )
            validated[key] = value
        elif isinstance(value, (int, float, bool)):
            validated[key] = value
        elif isinstance(value, list):
            # Validate each item in list
            validated_list = []
            for item in value:
                if isinstance(item, str):
                    if SQLInjectionPatterns.contains_injection(item):
                        raise ValueError(
                            f"List parameter '{key}' contains potential SQL injection"
                        )
                    validated_list.append(item)
                elif isinstance(item, (int, float, bool)):
                    validated_list.append(item)
            validated[key] = validated_list
        else:
            # Unknown type, skip
            validated[key] = value

    return validated


__all__ = [
    "SQLInjectionPatterns",
    "InputValidator",
    "validate_query_params",
]
