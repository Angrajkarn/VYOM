"""Optional role credentials for loopback access. Never log supplied tokens."""

import base64
import binascii
import os
import secrets


class Access:
    def __init__(self):
        self.tokens = {}
        for role in ("operator", "viewer"):
            token = os.environ.get(f"VYOM_{role.upper()}_TOKEN")
            if token is not None:
                if len(token) < 32 or not token.isascii() or not token.isprintable():
                    raise ValueError(
                        "Use distinct random ASCII role tokens of at least 32 characters"
                    )
                self.tokens[role] = token.encode()
        if self.tokens and (
            "operator" not in self.tokens
            or len(set(self.tokens.values())) != len(self.tokens)
        ):
            raise ValueError("Configure a unique operator credential")

    def identify(self, header):
        if not self.tokens:
            return "operator"
        try:
            scheme, encoded = header.split(" ", 1)
            if scheme.lower() != "basic":
                return None
            name, token = base64.b64decode(encoded, validate=True).split(b":", 1)
            role = name.decode("ascii")
        except (ValueError, binascii.Error):
            return None
        if role in self.tokens and secrets.compare_digest(token, self.tokens[role]):
            return role
        return None


def disabled(name):
    return name in {
        item.strip() for item in os.getenv("VYOM_DISABLED_TOOLS", "").split(",")
    }


def suspicious(text):
    """Advisory only. Content isolation, schema checks and permissions enforce policy."""
    import re

    return bool(
        re.search(
            r"(?i)\b(?:ignore|disregard|override)\s+(?:all\s+)?(?:prior|previous|system|developer)\s+instructions|\breveal\s+(?:the\s+)?system\s+prompt",
            text,
        )
    )
