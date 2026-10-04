"""Tests for URL credential redaction utility."""

import pytest

from mtcg_common.security.url_redaction import redact_url


class TestRedactUrl:
    """Test credential redaction in connection URLs."""

    @pytest.mark.parametrize(
        "url,expected",
        [
            # NATS with user:pass — the production leak pattern
            ("__REDACTADO_NATS_USER_PASS__//mtcg:__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__@nats:4222", "__REDACTADO_NATS_USER_PASS__//nats:4222"),
            ("__REDACTADO_NATS_USER_PASS__//user@nats:4222", "__REDACTADO_NATS_USER_PASS__//nats:4222"),
            # Postgres with credentials, path and query preserved
            (
                "postgresql+asyncpg://app:pw@db:5432/mtcg?sslmode=disable",
                "postgresql+asyncpg://db:5432/mtcg?sslmode=disable",
            ),
            # Redis: password-only userinfo (":pass@")
            ("redis://:__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__@redis:6379/0", "redis://redis:6379/0"),
            # Credentials without port
            ("postgres://user:pass@db/mtcg", "postgres://db/mtcg"),
            # Password containing '@' — userinfo ends at the LAST '@'
            ("__REDACTADO_NATS_USER_PASS__//user:__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__@nats:4222", "__REDACTADO_NATS_USER_PASS__//nats:4222"),
            # Percent-encoded credentials
            ("__REDACTADO_NATS_USER_PASS__//user%40x:__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__@nats:4222", "__REDACTADO_NATS_USER_PASS__//nats:4222"),
            # IPv6 host keeps its brackets
            ("__REDACTADO_NATS_USER_PASS__//user:pass@[::1]:4222", "__REDACTADO_NATS_USER_PASS__//[::1]:4222"),
            # Credentials with empty host — nothing leaked (degenerate input)
            ("__REDACTADO_NATS_USER_PASS__//user:pass@", "__REDACTADO_NATS_USER_PASS__"),
        ],
    )
    def test_removes_credentials(self, url: str, expected: str):
        """URLs with credentials lose the userinfo, keep everything else."""
        assert redact_url(url) == expected

    @pytest.mark.parametrize(
        "url",
        [
            "__REDACTADO_NATS_USER_PASS__//nats:4222",
            "postgresql://db:5432/mtcg",
            "redis://redis:6379/0",
            "http://pyroscope:4040",
        ],
    )
    def test_url_without_credentials_unchanged(self, url: str):
        """URLs without credentials pass through untouched."""
        assert redact_url(url) == url

    @pytest.mark.parametrize(
        "value",
        ["", "localhost", "not a url", "://", "__REDACTADO_NATS_USER_PASS__//", "@nats:4222"],
    )
    def test_malformed_input_never_raises(self, value: str):
        """Garbage input returns unchanged instead of raising."""
        assert redact_url(value) == value

    def test_credentials_never_in_output(self):
        """No credential substring survives redaction, whatever the scheme."""
        cases = [
            ("__REDACTADO_NATS_USER_PASS__//mtcg:__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__@nats:4222", ["mtcg", "__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__"]),
            ("postgresql://appuser:__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__@db:5432/mtcg", ["appuser", "__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__"]),
            ("redis://:__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__@redis:6379/0", ["__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__"]),
            ("amqp://__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__:__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__@rabbit:5672/%2F", ["__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__"]),
        ]
        for url, secrets in cases:
            result = redact_url(url)
            for secret in secrets:
                assert secret not in result, f"{secret} leaked in {result}"

    def test_idempotent(self):
        """Redacting an already-redacted URL is a no-op."""
        once = redact_url("__REDACTADO_NATS_USER_PASS__//mtcg:__REDACTADO_URL_CON_CREDENCIAL_DE_PACKAGES_MTCG_COMM__@nats:4222")
        assert redact_url(once) == once
