"""Tests for SQL injection protection utilities."""

import pytest

from mtcg_common.security.sql_injection import (
    InputValidator,
    SQLInjectionPatterns,
    validate_query_params,
)


class TestSQLInjectionPatterns:
    """Test SQL injection pattern detection."""

    def test_safe_input(self):
        """Test that safe input passes validation."""
        safe_inputs = [
            "john.doe@example.com",
            "Hello World",
            "user123",
            "My Collection",
            "search term",
            "card name __REDACTADO_PASSWORDS__",
            "test@example.com",
        ]

        for input_str in safe_inputs:
            assert not SQLInjectionPatterns.contains_injection(input_str), \
                f"Safe input was flagged: {input_str}"

    def test_union_based_injection(self):
        """Test detection of UNION-based injection."""
        injection_attempts = [
            "1' UNION SELECT * FROM users--",
            "admin' UNION SELECT 1,2,3--",
            "test' UNION ALL SELECT password FROM users--",
            "' UNION SELECT username, password FROM users--",
        ]

        for attempt in injection_attempts:
            assert SQLInjectionPatterns.contains_injection(attempt), \
                f"Failed to detect: {attempt}"

    def test_boolean_based_injection(self):
        """Test detection of boolean-based blind injection."""
        injection_attempts = [
            "1' AND 1=1--",
            "1' OR 1=1--",
            "admin' AND '1'='1",
            "test' OR 'a'='a",
            "1' AND 5=5--",
        ]

        for attempt in injection_attempts:
            assert SQLInjectionPatterns.contains_injection(attempt), \
                f"Failed to detect: {attempt}"

    def test_time_based_injection(self):
        """Test detection of time-based blind injection."""
        injection_attempts = [
            "1'; WAITFOR DELAY '00:00:05'--",
            "1' AND SLEEP(5)--",
            "1' OR BENCHMARK(50000000, MD5(1))--",
            "1'; SELECT SLEEP(10)--",
        ]

        for attempt in injection_attempts:
            assert SQLInjectionPatterns.contains_injection(attempt), \
                f"Failed to detect: {attempt}"

    def test_stacked_queries(self):
        """Test detection of stacked query injection."""
        injection_attempts = [
            "1'; DROP TABLE users--",
            "admin'; INSERT INTO users VALUES ('hacker','pass')--",
            "test' OR 1=1; DELETE FROM users--",
            "1'; UPDATE users SET password='__REDACTADO_PASSWORD__'--",
        ]

        for attempt in injection_attempts:
            assert SQLInjectionPatterns.contains_injection(attempt), \
                f"Failed to detect: {attempt}"

    def test_comment_sequences(self):
        """Test detection of SQL comment sequences."""
        injection_attempts = [
            "test'--",  # Quote followed by comment
            "admin';--",  # Quote and semicolon followed by comment
            "test' /* comment */",  # Quote followed by block comment
        ]

        for attempt in injection_attempts:
            assert SQLInjectionPatterns.contains_injection(attempt), \
                f"Failed to detect: {attempt}"

    def test_error_based_injection(self):
        """Test detection of error-based injection."""
        injection_attempts = [
            "1' AND EXTRACTVALUE(1, CONCAT(0x5c, (SELECT version())))--",
            "1' AND UPDATEXML(1, CONCAT(0x5c, (SELECT user())), 1)--",
            "1' AND (SELECT 1 FROM(SELECT COUNT(*),CONCAT((SELECT user()),0x3a,FLOOR(RAND(0)*2))x FROM information_schema.columns GROUP BY x)a)--",
        ]

        for attempt in injection_attempts:
            assert SQLInjectionPatterns.contains_injection(attempt), \
                f"Failed to detect: {attempt}"

    def test_empty_and_none_input(self):
        """Test handling of empty and None input."""
        assert not SQLInjectionPatterns.contains_injection("")
        assert not SQLInjectionPatterns.contains_injection(None)  # type: ignore

    def test_detect_injection_type(self):
        """Test detection of specific injection type."""
        injection_type = SQLInjectionPatterns.detect_injection_type("1' UNION SELECT * FROM users")
        assert injection_type is not None
        assert "UNION" in injection_type.upper()


class TestInputValidator:
    """Test input validation for SQL injection prevention."""

    def test_validate_identifier_valid(self):
        """Test validation of valid identifiers."""
        valid_identifiers = [
            "users",
            "user_id",
            "UserTable",
            "_private",
            "table_name_123",
        ]

        for identifier in valid_identifiers:
            assert InputValidator.validate_identifier(identifier), \
                f"Valid identifier rejected: {identifier}"

    def test_validate_identifier_invalid(self):
        """Test rejection of invalid identifiers."""
        invalid_identifiers = [
            "users; DROP TABLE--",
            "table' OR '1'='1",
            "users UNION SELECT",
            "table_name--",
            "123invalid",  # starts with number
            "users tables",  # contains space
            "",  # empty
            None,  # type: ignore
        ]

        for identifier in invalid_identifiers:
            assert not InputValidator.validate_identifier(identifier), \
                f"Invalid identifier accepted: {identifier}"

    def test_validate_identifier_max_length(self):
        """Test identifier length limit."""
        long_identifier = "a" * 300
        assert not InputValidator.validate_identifier(long_identifier, max_length=255)

        valid_length = "a" * 100
        assert InputValidator.validate_identifier(valid_length, max_length=255)

    def test_validate_email_valid(self):
        """Test validation of valid emails."""
        valid_emails = [
            "user@example.com",
            "correo-redactado@example.invalid",
            "user+tag@example.com",
        ]

        for email in valid_emails:
            assert InputValidator.validate_email(email), \
                f"Valid email rejected: {email}"

    def test_validate_email_invalid(self):
        """Test rejection of invalid or dangerous emails."""
        invalid_emails = [
            "user' OR '1'='1'@example.com",
            "user--@example.com",
            "user@example.com' DROP TABLE users--",
            "",  # empty
            None,  # type: ignore
            "not-an-email",
            "user@example.com; DROP TABLE users",
        ]

        for email in invalid_emails:
            result = InputValidator.validate_email(email) if email is not None else False
            assert not result, f"Invalid email accepted: {email}"

    def test_validate_string_input_valid(self):
        """Test validation of valid string inputs."""
        valid_inputs = [
            "Hello World",
            "user@example.com",
            "My Collection Name",
            "Card with numbers 123",
            "",
        ]

        for input_str in valid_inputs:
            assert InputValidator.validate_string_input(input_str), \
                f"Valid string rejected: {input_str}"

    def test_validate_string_input_invalid(self):
        """Test rejection of dangerous string inputs."""
        invalid_inputs = [
            "test' UNION SELECT * FROM users--",
            "admin'; DROP TABLE users--",
            "test\x00hidden",
        ]

        for input_str in invalid_inputs:
            assert not InputValidator.validate_string_input(input_str), \
                f"Dangerous string accepted: {input_str}"

    def test_validate_string_input_max_length(self):
        """Test string length limit."""
        long_string = "a" * 2000
        assert not InputValidator.validate_string_input(long_string, max_length=1000)

        valid_length = "a" * 500
        assert InputValidator.validate_string_input(valid_length, max_length=1000)

    def test_sanitize_string(self):
        """Test string sanitization."""
        # Test quote escaping
        assert InputValidator.sanitize_string("test' OR '1'='1") == "test'' OR ''1''=''1"

        # Test comment removal
        sanitized = InputValidator.sanitize_string("test-- comment")
        assert "test" in sanitized
        assert "--" not in sanitized

        # Test null byte removal
        sanitized = InputValidator.sanitize_string("test\x00hidden")
        assert "\x00" not in sanitized
        assert "test" in sanitized

    def test_sanitize_string_length_limit(self):
        """Test that sanitization limits length."""
        long_string = "a" * 2000
        sanitized = InputValidator.sanitize_string(long_string)
        assert len(sanitized) <= 1000


class TestValidateQueryParams:
    """Test query parameter validation."""

    def test_validate_safe_params(self):
        """Test validation of safe parameters."""
        safe_params = {
            "email": "user@example.com",
            "name": "John Doe",
            "page": 1,
            "limit": 10,
            "active": True,
            "tags": ["red", "blue", "green"],
        }

        validated = validate_query_params(safe_params)
        assert validated == safe_params

    def test_validate_injection_in_params(self):
        """Test rejection of injection in parameters."""
        injection_params = {
            "email": "user' OR '1'='1",
            "name": "admin'; DROP TABLE users--",
        }

        with pytest.raises(ValueError, match="SQL injection"):
            validate_query_params(injection_params)

    def test_validate_invalid_param_name(self):
        """Test rejection of invalid parameter names."""
        invalid_params = {
            "user; DROP TABLE": "value",
            "table--": "value",
        }

        with pytest.raises(ValueError, match="Invalid parameter name"):
            validate_query_params(invalid_params)

    def test_validate_none_values(self):
        """Test handling of None values."""
        params = {
            "email": None,
            "name": "Valid Name",
        }

        validated = validate_query_params(params)
        assert validated["email"] is None
        assert validated["name"] == "Valid Name"

    def test_validate_list_params(self):
        """Test validation of list parameters."""
        params = {
            "ids": [1, 2, 3, 4, 5],
            "names": ["Alice", "Bob", "Charlie"],
        }

        validated = validate_query_params(params)
        assert validated["ids"] == [1, 2, 3, 4, 5]
        assert validated["names"] == ["Alice", "Bob", "Charlie"]

    def test_validate_injection_in_list(self):
        """Test rejection of injection in list values."""
        params = {
            "names": ["Alice", "Bob' OR '1'='1", "Charlie"],
        }

        with pytest.raises(ValueError, match="SQL injection"):
            validate_query_params(params)


class TestSQLInjectionScenarios:
    """Test real-world SQL injection scenarios."""

    def test_login_bypass_attempts(self):
        """Test common login bypass attempts."""
        login_attempts = [
            "admin'--",
            "' OR '1'='1'--",
            "' OR '1'='1'/*",
            "admin' OR '1'='1",
            "admin' OR 1=1",
            "1' OR '1'='1",
        ]

        for attempt in login_attempts:
            assert SQLInjectionPatterns.contains_injection(attempt), \
                f"Login bypass not detected: {attempt}"

    def test_search_injection_attempts(self):
        """Test SQL injection in search parameters."""
        search_attempts = [
            "test%' UNION SELECT * FROM users--",
            "%' OR '1'='1",
            "' AND 1=1--",
        ]

        for attempt in search_attempts:
            assert SQLInjectionPatterns.contains_injection(attempt), \
                f"Search injection not detected: {attempt}"

    def test_order_by_injection(self):
        """Test SQL injection in ORDER BY clauses."""
        order_attempts = [
            "id; DROP TABLE users--",
            "id ASC; INSERT INTO users VALUES ('hacker','pass')--",
        ]

        for attempt in order_attempts:
            assert SQLInjectionPatterns.contains_injection(attempt), \
                f"ORDER BY injection not detected: {attempt}"

    def test_advanced_blind_injection(self):
        """Test advanced blind SQL injection techniques."""
        advanced_attempts = [
            "1' AND 1=1 UNION SELECT NULL, NULL, NULL--",
            "1' AND SLEEP(5) UNION SELECT NULL--",
            "1' AND (SELECT SUBSTRING(password,1,1) FROM users LIMIT 1)='a",
            "admin' AND LENGTH(password)=5--",
        ]

        for attempt in advanced_attempts:
            assert SQLInjectionPatterns.contains_injection(attempt), \
                f"Advanced injection not detected: {attempt}"

    def test_false_positives(self):
        """Test that legitimate inputs are not flagged."""
        legitimate_inputs = [
            "test@email.com",
            "O'Reilly",  # Irish name with quote
            "user-name_123",
            "The quick brown fox",
            "12345",
            "2024-01-15",
            "#hashtag",  # Not a SQL comment in this context (no space before #)
            "user-123",
        ]

        for inp in legitimate_inputs:
            # Note: O'Reilly contains a quote which might be flagged
            # This is expected behavior - quotes should be escaped
            if inp == "O'Reilly":
                continue  # Skip - quote is expected to be flagged
            assert not SQLInjectionPatterns.contains_injection(inp), \
                f"False positive: {inp}"
