"""Keeps passwords, tokens, verification codes, and addresses out of staging test output.

`scrub` is applied by tests/staging/conftest.py to every failure report and captured output of a
staging test (terminal, JUnit XML, logs). Known secrets (the passwords and tokens of the accounts
in use, a code typed at the prompt) are removed by value; the patterns catch the rest.
"""

import re

MASK = "[redacted]"
_registered: set[str] = set()


def register_secret(value: str) -> None:
    """Remembers a value that appeared at run time (a code typed at the prompt, a password)."""
    if value:
        _registered.add(value)
_JWT = re.compile(r"eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]*")
_BEARER = re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{8,}")
_KEYED = re.compile(
    r"""(?ix)
    (["']?(?:password|new_password|code|verification_code|token|access_token|refresh_token|refresh|secret|authorization|api[_-]?key)["']?
     \s*[:=]\s*)
    (["']?)[^\s,"'}\]\)]+
    """
)
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def scrub(text: str, secrets=()) -> str:
    """The text with every known secret and every secret-looking value replaced by [redacted]."""
    for secret in sorted({s for s in (*secrets, *_registered) if s and len(s) >= 3}, key=len, reverse=True):
        text = text.replace(secret, MASK)
    text = _JWT.sub(MASK, text)
    text = _BEARER.sub(lambda m: m.group(1) + MASK, text)
    text = _KEYED.sub(lambda m: m.group(1) + m.group(2) + MASK, text)
    return _EMAIL.sub(MASK, text)


_SECRET_NAME = re.compile(r"(?i)^STAGING_.*(PASSWORD|EMAIL|TOKEN|SECRET|CODE)")


def secrets_from_environment(environ) -> set[str]:
    """The values of the STAGING_* variables that hold credentials or addresses. Needed because a
    failure while a fixture is still being set up has no finished helper objects to ask."""
    return {value for name, value in environ.items() if _SECRET_NAME.match(name) and value}


def secrets_of(objects) -> set[str]:
    """Secret values held by the helper objects of a test (members with tokens and passwords)."""
    found = set()
    for obj in objects:
        for name in ("access", "refresh_token", "password", "email", "device_token"):
            value = getattr(obj, name, None)
            if isinstance(value, str):
                found.add(value)
        accounts = getattr(obj, "accounts", None)  # the staging Config
        if isinstance(accounts, dict):
            for email, password in accounts.values():
                found.update((email, password))
            lock = getattr(obj, "lock_account", None)
            found.update(lock or ())
            found.add(getattr(obj, "interactive_email", None) or "")
    return found
