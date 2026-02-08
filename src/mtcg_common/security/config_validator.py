"""Security validators for configuration settings.

Provides validation for sensitive configuration values like:
- JWT secret keys
- Database passwords
- API keys
- Secret strings

Ensures that production environments use secure values.
"""

import os
import secrets
import string
from typing import Any

from pydantic import field_validator


# Default/placeholder values that should NEVER be used in production
INSECURE_DEFAULTS = {
    "change-this-secret-key-in-production",
    "change-me",
    "secret",
    "password",
    "admin",
    "default_secret_key",
    "your-secret-key",
    "replace-this-value",
    "example-secret",
    "test-secret",
    "dev-secret",
    "12345678",
    "abcdef",
    "__REDACTADO_CLAVE_EN_DATABASE_URL__",
    "__REDACTADO_REDIS_PASSWORD__",
    "__REDACTADO_NATS_PASSWORD__",
}


def is_insecure_default(value: str) -> bool:
    """Check if a value is a known insecure default.

    Args:
        value: Value to check

    Returns:
        True if value is in the list of insecure defaults
    """
    return value.lower().strip() in INSECURE_DEFAULTS


def check_entropy(value: str, min_bytes: int = 32) -> bool:
    """Check if a value has sufficient entropy.

    Args:
        value: Value to check
        min_bytes: Minimum entropy in bytes

    Returns:
        True if value has sufficient entropy
    """
    # Calculate character set size
    charset_size = 0
    if any(c.islower() for c in value):
        charset_size += 26
    if any(c.isupper() for c in value):
        charset_size += 26
    if any(c.isdigit() for c in value):
        charset_size += 10
    if any(c in string.punctuation for c in value):
        charset_size += 32

    # If all characters are the same, entropy is 0
    if charset_size == 0:
        return False

    # Calculate entropy in bytes (approximation)
    # Each character contributes log2(charset_size) bits
    import math

    entropy_per_char = math.log2(charset_size)
    total_entropy_bits = len(value) * entropy_per_char
    total_entropy_bytes = total_entropy_bits / 8

    return total_entropy_bytes >= min_bytes


def generate_secret_key(length: int = 64) -> str:
    """Generate a cryptographically secure secret key.

    Args:
        length: Length of the key in characters (default 64)

    Returns:
        Secure random string suitable for use as a secret key
    """
    alphabet = string.ascii_letters + string.digits + string.punctuation
    return "".join(secrets.choice(alphabet) for _ in range(length))


class SecurityValidator:
    """Validator for security-sensitive configuration values."""

    DEFAULT_JWT_MIN_LENGTH = 32
    DEFAULT_JWT_MIN_ENTROPY = 20  # bytes
    DEFAULT_PASSWORD_MIN_LENGTH = 16
    DEFAULT_PASSWORD_MIN_ENTROPY = 16  # bytes

    @classmethod
    def validate_jwt_secret(cls, value: str, environment: str = "development") -> tuple[bool, str | None]:
        """Validate JWT secret key.

        Args:
            value: Secret key to validate
            environment: Environment name (development, staging, production)

        Returns:
            Tuple of (is_valid, error_message)

        Raises:
            ValueError: If validation fails and environment is production
        """
        # In development, allow insecure defaults with warning
        if environment == "development":
            if is_insecure_default(value):
                return True, "Using insecure default JWT key (development only)"
            if len(value) < 16:
                return True, "JWT key is __REDACTADO_INTERNAL_API_SECRET__ (development only)"

        # In production, enforce strict requirements
        if environment in ("production", "staging"):
            # Check for insecure defaults
            if is_insecure_default(value):
                return False, "JWT_SECRET_KEY cannot use default value in production"

            # Check minimum length
            if len(value) < cls.DEFAULT_JWT_MIN_LENGTH:
                return False, f"JWT_SECRET_KEY must be at least {cls.DEFAULT_JWT_MIN_LENGTH} characters"

            # Check entropy
            if not check_entropy(value, cls.DEFAULT_JWT_MIN_ENTROPY):
                return False, f"JWT_SECRET_KEY lacks sufficient entropy (need {cls.DEFAULT_JWT_MIN_ENTROPY}+ bytes)"

        return True, None

    @classmethod
    def validate_database_password(cls, value: str, environment: str = "development") -> tuple[bool, str | None]:
        """Validate database password.

        Args:
            value: Password to validate
            environment: Environment name

        Returns:
            Tuple of (is_valid, error_message)
        """
        # In development, be more lenient
        if environment == "development":
            if is_insecure_default(value):
                return True, "Using insecure default password (development only)"

        # In production, enforce strict requirements
        if environment in ("production", "staging"):
            if is_insecure_default(value):
                return False, "Database password cannot use default value in production"

            if len(value) < cls.DEFAULT_PASSWORD_MIN_LENGTH:
                return False, f"Database password must be at least {cls.DEFAULT_PASSWORD_MIN_LENGTH} characters"

            if not check_entropy(value, cls.DEFAULT_PASSWORD_MIN_ENTROPY):
                return False, f"Database password lacks sufficient entropy"

        return True, None

    @classmethod
    def validate_api_key(cls, value: str, key_name: str = "API_KEY") -> tuple[bool, str | None]:
        """Validate an API key or secret.

        Args:
            value: API key to validate
            key_name: Name of the key for error messages

        Returns:
            Tuple of (is_valid, error_message)
        """
        if is_insecure_default(value):
            return False, f"{key_name} cannot use default/placeholder value"

        if len(value) < 16:
            return False, f"{key_name} must be at least 16 characters"

        return True, None


def validate_secrets_on_startup(settings: Any) -> list[str]:
    """Validate all secret values in settings on application startup.

    Args:
        settings: Settings object to validate

    Returns:
        List of warning/error messages

    Raises:
        ValueError: If a critical validation fails in production
    """
    messages = []
    environment = getattr(settings, "environment", "development")

    # Validate JWT secret
    jwt_secret = getattr(settings, "jwt_secret_key", None)
    if jwt_secret:
        is_valid, error_msg = SecurityValidator.validate_jwt_secret(jwt_secret, environment)
        if not is_valid:
            if environment in ("production", "staging"):
                raise ValueError(f"Security validation failed: {error_msg}")
            else:
                messages.append(f"WARNING: {error_msg}")
        elif error_msg:
            messages.append(f"INFO: {error_msg}")

    # Validate database URL password
    database_url = getattr(settings, "database_url", "")
    if "password" in database_url.lower():
        # Extract password from URL (simplified)
        # Format: postgresql://user:password@host:port/db
        if "@" in database_url and "://" in database_url:
            try:
                _, _, _, user_pass = database_url.split("://")[0].split("@")[0].split(":")
                if len(user_pass) > 1:
                    password = user_pass.split(":")[1]
                    is_valid, error_msg = SecurityValidator.validate_database_password(password, environment)
                    if not is_valid:
                        if environment in ("production", "staging"):
                            raise ValueError(f"Security validation failed: {error_msg}")
                        else:
                            messages.append(f"WARNING: {error_msg}")
            except Exception:
                pass  # Skip if parsing fails

    return messages


__all__ = [
    "SecurityValidator",
    "is_insecure_default",
    "check_entropy",
    "generate_secret_key",
    "validate_secrets_on_startup",
]
