"""Redaction. On by default once analysis exists. Not implemented in M0."""


def redact(text: str) -> str:
    """Return text with credential-shaped substrings removed.

    Not implemented in M0. There is no flag that turns redaction off.
    """
    del text
    raise NotImplementedError("not implemented in M0")
