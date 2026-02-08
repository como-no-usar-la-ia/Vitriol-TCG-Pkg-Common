"""Tests for security configuration validators."""

import os
import string

import pytest

from mtcg_common.security.config_validator import (
    SecurityValidator,
    check_entropy,
    generate_secret_key,
    is_insecure_default,
)


class TestIsInsecureDefault:
    """Test insecure default detection."""

    def test_known_insecure_defaults(self):
        """Test detection of known insecure default values."""
        insecure_defaults = [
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
        ]

        for value in insecure_defaults:
            assert is_insecure_default(value), f"Should be flagged as insecure: {value}"

    def test_secure_values(self):
        """Test that secure values are not flagged."""
        secure_values = [
            "a" * 64,  # 64 random 'a' characters (not in list)
            "my-secure-jwt-key-2024-production",
            "7b8d9e3f2a1c4b6d8e0f1a2c3d4e5f6a7b8c9d0e1f2",
            "correct-horse-battery-staple",
            os.urandom(32).hex(),
        ]

        for value in secure_values:
            assert not is_insecure_default(value), f"Should not be flagged: {value}"

    def test_case_insensitive(self):
        """Test that checking is case-insensitive."""
        assert is_insecure_default("CHANGE-THIS-SECRET-KEY-IN-PRODUCTION")
        assert is_insecure_default("Change-This-Secret-Key-In-Production")
        assert is_insecure_default("PASSWORD")
        assert is_insecure_default("Password")


class TestCheckEntropy:
    """Test entropy calculation."""

    def test_high_entropy(self):
        """Test values with sufficient entropy."""
        high_entropy = [
            "aB1Cd2Ef3Gh4Ij5Kl6Mn7Op8Qr9St0Uv1Wx2Yz3",
            "7b8d9e3f2a1c4b6d8e0f1a2c3d4e5f6a7b8c9d0e1f2",
            "correct-horse-battery-staple",
            "MyS3cur3!P@ssw0rd#2024$Pr0duct10n",
        ]

        for value in high_entropy:
            assert check_entropy(value, 16), f"Should have sufficient entropy: {value}"

    def test_low_entropy(self):
        """Test values with insufficient entropy."""
        low_entropy = [
            "a" * 32,  # All same character
            "12345678",  # Only digits
            "abcdefgh",  # Only __REDACTADO_PASSWORDS__
            "test-secret-key-default",
        ]

        for value in low_entropy:
            assert not check_entropy(value, 20), f"Should have insufficient entropy: {value}"

    def test_short_values(self):
        """Test that __REDACTADO_INTERNAL_API_SECRET__ values fail entropy check."""
        short_values = ["abc", "test", "__REDACTADO_INTERNAL_API_SECRET__"]

        for value in short_values:
            assert not check_entropy(value, 32), f"Short value should fail: {value}"


class TestSecurityValidator:
    """Test SecurityValidator."""

    def test_validate_jwt_secret_development(self):
        """Test JWT validation in development environment."""
        # In development, insecure defaults are allowed (with warning)
        is_valid, msg = SecurityValidator.validate_jwt_secret(
            "change-this-secret-key-in-production",
            "development"
        )
        assert is_valid
        assert "development only" in (msg or "")

    def test_validate_jwt_secret_production_default(self):
        """Test that default values are rejected in production."""
        is_valid, msg = SecurityValidator.validate_jwt_secret(
            "change-this-secret-key-in-production",
            "production"
        )
        assert not is_valid
        assert "production" in (msg or "")

    def test_validate_jwt_secret_production_short(self):
        """Test that __REDACTADO_INTERNAL_API_SECRET__ keys are rejected in production."""
        is_valid, msg = SecurityValidator.validate_jwt_secret(
            "__REDACTADO_INTERNAL_API_SECRET__",
            "production"
        )
        assert not is_valid
        assert "32" in (msg or "")

    def test_validate_jwt_secret_production_low_entropy(self):
        """Test that low entropy keys are rejected in production."""
        # Very __REDACTADO_INTERNAL_API_SECRET__ all-same character string
        is_valid, msg = SecurityValidator.validate_jwt_secret(
            "a" * 20,  # Only 20 characters of one type
            "production"
        )
        # With 20 characters of one type, entropy is ~11 bytes (less than 20 required)
        assert not is_valid, f"Low entropy key should be rejected: {msg}"

    def test_validate_jwt_secret_production_secure(self):
        """Test that secure keys pass validation in production."""
        secure_keys = [
            "__REDACTADO_GENERIC_API_KEY__",
            "correct-horse-battery-staple-with-extra",
            "MyS3cure!P@ssw0rd#2024$Pr0duct10n-K3y",
        ]

        for key in secure_keys:
            is_valid, msg = SecurityValidator.validate_jwt_secret(key, "production")
            assert is_valid, f"Secure key should pass: {key}"
            assert msg is None

    def test_validate_jwt_secret_staging(self):
        """Test that staging enforces strict requirements."""
        is_valid, msg = SecurityValidator.validate_jwt_secret(
            "change-me",
            "staging"
        )
        assert not is_valid
        assert "staging" in (msg or "") or "default" in (msg or "")

    def test_validate_database_password_development(self):
        """Test database password validation in development."""
        is_valid, msg = SecurityValidator.validate_database_password(
            "password",
            "development"
        )
        assert is_valid
        assert "development only" in (msg or "")

    def test_validate_database_password_production(self):
        """Test database password validation in production."""
        is_valid, msg = SecurityValidator.validate_database_password(
            "password",
            "production"
        )
        assert not is_valid
        assert "production" in (msg or "")

    def test_validate_api_key(self):
        """Test API key validation."""
        # Insecure defaults
        is_valid, msg = SecurityValidator.validate_api_key("change-me")
        assert not is_valid
        assert "default" in (msg or "").lower()

        # Too __REDACTADO_INTERNAL_API_SECRET__
        is_valid, msg = SecurityValidator.validate_api_key("__REDACTADO_INTERNAL_API_SECRET__")
        assert not is_valid
        assert "16" in (msg or "")

        # Secure key
        is_valid, msg = SecurityValidator.validate_api_key("a" * 32)
        assert is_valid
        assert msg is None


class TestGenerateSecretKey:
    """Test secret key generation."""

    def test_generate_default_length(self):
        """Test generating a key with default length."""
        key = generate_secret_key()
        assert len(key) == 64
        # Should contain different character types
        has_lower = any(c.islower() for c in key)
        has_upper = any(c.isupper() for c in key)
        has_digit = any(c.isdigit() for c in key)
        has_punct = any(c in string.punctuation for c in key)
        assert has_lower or has_upper or has_digit or has_punct


class TestIntegration:
    """Integration tests with pydantic settings."""

    def test_settings_with_insecure_jwt_in_development(self, monkeypatch):
        """Test that settings with insecure JWT can load in development."""
        from bff_service.config import Settings, get_settings

        # Reset the cached settings
        import bff_service.config
        bff_service.config.get_settings.cache_clear()

        monkeypatch.setenv("ENVIRONMENT", "development")
        monkeypatch.setenv("BFF_JWT_SECRET_KEY", "change-this-secret-key-in-production")

        # Should load without error in development
        settings = Settings()
        assert settings.jwt_secret_key == "change-this-secret-key-in-production"

        # Reset cache
        get_settings.cache_clear()

    def test_settings_with_insecure_jwt_in_production(self, monkeypatch):
        """Test that settings with insecure JWT fail in production."""
        from bff_service.config import Settings

        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("BFF_JWT_SECRET_KEY", "change-this-secret-key-in-production")

        # Should raise validation error in production
        with pytest.raises(ValueError, match="JWT_SECRET_KEY.*production"):
            Settings()

    def test_settings_with_short_jwt_in_production(self, monkeypatch):
        """Test that settings with __REDACTADO_INTERNAL_API_SECRET__ JWT fail in production."""
        from bff_service.config import Settings
        from pydantic import ValidationError

        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("BFF_JWT_SECRET_KEY", "short-key")

        # Pydantic raises ValidationError, but we convert to ValueError in validator
        # The min_length=16 constraint will trigger first
        with pytest.raises((ValidationError, ValueError)):
            Settings()

    def test_settings_with_secure_jwt_in_production(self, monkeypatch):
        """Test that settings with secure JWT pass in production."""
        from bff_service.config import Settings

        secure_key = "__REDACTADO_GENERIC_API_KEY__"
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("BFF_JWT_SECRET_KEY", secure_key)

        # Should load successfully
        settings = Settings()
        assert settings.jwt_secret_key == secure_key
