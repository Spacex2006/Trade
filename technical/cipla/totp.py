"""Time-based one-time passwords (RFC 6238), the 6-digit codes authenticator apps show.

Angel One requires one at every login. The code is HMAC-SHA1 of the number of
30-second steps since 1970, keyed with the secret shown when TOTP is enabled,
so the client can compute it itself instead of asking a person to type it.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import struct
import time


def totp_now(secret_b32: str, at: float | None = None, step: int = 30, digits: int = 6) -> str:
    """RFC 6238 TOTP code — the same rotating code shown by an authenticator app."""
    cleaned = "".join(secret_b32.split()).upper()
    key = base64.b32decode(cleaned + "=" * ((-len(cleaned)) % 8), casefold=False)
    counter = int((time.time() if at is None else at) // step)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(code % (10**digits)).zfill(digits)


if __name__ == "__main__":
    # RFC 6238 test vector: ASCII "12345678901234567890", t=59 s, 8 digits -> 94287082
    print(totp_now("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", at=59, digits=8))
