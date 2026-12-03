import time

import pytest

from spindle.redact import redact

# Samples are assembled at run time so no credential-shaped literal is committed.
_FILL = "Ab3" * 20
_DASH = "-" * 5
_KEY_BODY = "MIIEvQIBADANBg" * 5
_BEGIN = f"{_DASH}BEGIN RSA PRIVATE KEY{_DASH}"
_END = f"{_DASH}END RSA PRIVATE KEY{_DASH}"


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
    "secret",
    [
        "sk-" + "ant-api03-" + _FILL[:12] + "_" + _FILL[:30],
        "sk_live_" + _FILL[:24],
    ],
)
def test_underscored_keys_are_removed_whole(secret: str) -> None:
    out = redact(f"export ANTHROPIC_API_KEY={secret} end")
    assert secret[-20:] not in out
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


@pytest.mark.parametrize(
    "template",
    [
        '{{"GITLAB_TOKEN": "{}"}}',
        '{{\\"ANTHROPIC_API_KEY\\": \\"{}\\"}}',
        '"SecretAccessKey": "{}"',
        '"SessionToken": "{}"',
        "api_key = {}",
        "password: {}",
        "DB_PASSWORD=Ab!{}",
        "Server=x;Password={}",
        "postgres://admin:Pa$${}@db/x",
        "postgres://admin:p@ss{}@db/x",
        "Server=x;Password=Sup3r*{};",
        "Authorization: Basic {}",
        "Authorization: Bearer abcdefgh+{}",
        "Token: {}",
        "clientToken: '{}'",
        "secret:{}'",
        "eyJhbGciOiJIUzI1NiJ9.eyJ{}.",
    ],
)
def test_quoted_and_punctuated_secrets(template: str) -> None:
    value = _FILL[:40]
    assert value not in redact(template.format(value))


@pytest.mark.parametrize("newline", ["\n", "\\n", "\\\\n", "\n     2\t"])
def test_private_key_block(newline: str) -> None:
    out = redact(f"key: {_BEGIN}{newline}{_KEY_BODY}{newline}{_END} done")
    assert _KEY_BODY not in out
    assert out == "key: [REDACTED-PRIVATE-KEY] done"


@pytest.mark.parametrize(
    "layout",
    [
        "1→{begin}\n2→{body}",
        "7:{begin}\n8:{body}",
        "3|{begin}\n4|{body}",
        "-{begin}\n-{body}",
        "{begin}\nProc-Type: 4,ENCRYPTED\nDEK-Info: AES-256-CBC,0A1B\n\n{body}",
        "{begin}\nVersion: GnuPG v2\n\n{body}",
        "{begin}\n{body}\\/{body}",
    ],
)
@pytest.mark.parametrize("ending", ["", "\n" + _END])
def test_private_key_layouts(layout: str, ending: str) -> None:
    assert _KEY_BODY not in redact(layout.format(begin=_BEGIN, body=_KEY_BODY) + ending)


def test_truncated_key_leaves_following_prose() -> None:
    out = redact(f"{_BEGIN}\n{_KEY_BODY}\n\nwhy does this fail to load")
    assert _KEY_BODY not in out
    assert out.endswith("\n\nwhy does this fail to load")


def test_redaction_is_idempotent() -> None:
    once = redact("API_TOKEN=" + _FILL[:30] + " postgres://u:" + _FILL[:20] + "@h/db")
    assert redact(once) == once


@pytest.mark.parametrize(
    "unit",
    ["a", "0123456789abcdef", "a.", "eyJ", "TOKEN", "&pwd=abcdefgh", f"{_DASH}BEGIN PRIVATE KEY"],
)
def test_long_runs_do_not_stall(unit: str) -> None:
    text = unit * (300_000 // len(unit))
    started = time.perf_counter()
    redact(text)
    # Generous for slow runners; a quadratic pattern takes minutes here.
    assert time.perf_counter() - started < 10


@pytest.mark.parametrize(
    "text",
    [
        "MAX_TOKENS=4096",
        "export API_TOKEN=$OTHER_VALUE",
        "https://example.test/path:thing",
        "password = read_password(prompt)",
        "token: the_next_one_in_the_waiting_list",
        f"search for {_DASH}BEGIN PRIVATE KEY{_DASH} in the tree",
    ],
)
def test_ordinary_text_is_untouched(text: str) -> None:
    assert redact(text) == text
