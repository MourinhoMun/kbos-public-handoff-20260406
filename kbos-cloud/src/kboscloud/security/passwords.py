from __future__ import annotations

import hashlib
import hmac


def hash_password(password: str, *, salt: str, rounds: int = 200_000) -> str:
    pw = password.encode("utf-8")
    s = salt.encode("utf-8")
    dk = hashlib.pbkdf2_hmac("sha256", pw, s, rounds)
    return f"pbkdf2_sha256${rounds}${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, rounds_s, salt, hexhash = stored.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        rounds = int(rounds_s)
    except Exception:
        return False

    expected = hash_password(password, salt=salt, rounds=rounds)
    return hmac.compare_digest(expected, stored)
