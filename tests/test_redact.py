import pytest

from spindle.redact import redact

# Samples are assembled at run time so no credential-shaped literal is committed.
_FILL = "Ab3" * 20
_DASH = "-" * 5
_KEY_BODY = "MIIEvQIBADANBg" * 5


@pytest.mark.parametrize(
    "secret",
    [
        "gho_" + _FILL[:36],
        "github_pat_" + _FILL[:40],
        "glpat-" + _FILL[:24],
        "lin_api_" + _FILL[:40],
        "xoxb-" + _FILL[:30],
        "AIza" + _FILL[:35],
        "AKIA" + "ABCD2345" * 2,
        ".".join(("eyJ" + _FILL[:12], "eyJ" + _FILL[:12], _FILL[:16])),
    ],
)
def test_token_shapes_are_removed(secret: str) -> None:
    out = redact(f"value {secret} end")
    assert secret not in out
    assert "REDACTED" in out
    assert out.endswith(" end")


@pytest.mark.parametrize(
    ("before", "secret", "after"),
    [
        ("postgres://admin:", "hunter2hunter2", "@db.example.test/app"),
        ("export WIDGET_API_TOKEN=", _FILL[:24], " "),
        ("aws_secret_access_key = ", _FILL[:40], "\n"),
        ("Server=x;Password=", "s3cretvalue", ";Timeout=3"),
    ],
)
def test_assigned_secrets_keep_their_context(before: str, secret: str, after: str) -> None:
    assert redact(before + secret + after) == before + "[REDACTED]" + after


@pytest.mark.parametrize("newline", ["\n", "\\n", "\\\\n", "\n     2\t"])
def test_private_key_block(newline: str) -> None:
    begin = f"{_DASH}BEGIN RSA PRIVATE KEY{_DASH}"
    end = f"{_DASH}END RSA PRIVATE KEY{_DASH}"
    out = redact(f"key: {begin}{newline}{_KEY_BODY}{newline}{end} done")
    assert _KEY_BODY not in out
    assert out == "key: [REDACTED-PRIVATE-KEY] done"


@pytest.mark.parametrize(
    "text",
    [
        "MAX_TOKENS=4096",
        "export API_TOKEN=$OTHER_VALUE",
        "https://example.test/path:thing",
        f"search for {_DASH}BEGIN PRIVATE KEY{_DASH} in the tree",
    ],
)
def test_ordinary_text_is_untouched(text: str) -> None:
    assert redact(text) == text
