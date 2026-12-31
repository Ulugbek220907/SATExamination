"""
Sign-in with Google: checking, on the server, the ID token that Google's button hands to the page.

It is checked the way Google asks (https://developers.google.com/identity/gsi/web/guides/verify-google-id-token): Google's
signature (RS256, against the public keys it publishes), made by Google, made for this site, not expired, email confirmed.
Adapted from TestDay's mockexam/google_signin.py. There is no client secret and no library: an RS256 check is one modular power.

Switched on by GOOGLE_CLIENT_ID, which is public. Without it the site has no sign-in.
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import threading
import time
import urllib.request

log = logging.getLogger("exam.signin")
CERTS_URL = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = ("accounts.google.com", "https://accounts.google.com")
CLIENT_ID = re.compile(r"[\w-]+\.apps\.googleusercontent\.com")
LEEWAY = 60  # seconds between this clock and Google's
KEEP = 3600  # Google's keys are kept this long; it announces a new one well before using it
RETRY = 60  # a token that names an unknown key makes us look again, but not more often than this
SHA256_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")  # RFC 8017, section 9.2


class SignInError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def client_id():
    """The client ID, or '' when it is missing or is something else: it is shown to every visitor, so a pasted secret must not pass."""
    value = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    if value and not CLIENT_ID.fullmatch(value):
        log.error("GOOGLE_CLIENT_ID is not a client ID (it ends in .apps.googleusercontent.com). Sign-in stays off.")
        return ""
    return value


def admins():
    """The addresses that may add tests, from ADMIN_EMAILS (separated by commas or spaces). Google has confirmed whoever signs in with one."""
    return {e.lower() for e in re.split(r"[,;\s]+", os.environ.get("ADMIN_EMAILS", "")) if "@" in e}


def cookie_secret():
    """Signs the sign-in cookies. It is made from the database key, so the owner has nothing more to set."""
    base = os.environ.get("SESSION_SECRET", "").strip() or os.environ.get("SUPABASE_SECRET_KEY", "").strip() or secrets.token_hex(32)
    return hmac.new(base.encode(), b"sign-in cookies", hashlib.sha256).hexdigest()


def _bytes(text):
    if not isinstance(text, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", text):
        raise ValueError("not base64url")
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def signed(message, signature, n, e):
    """True for a valid RSASSA-PKCS1-v1_5 / SHA-256 signature. The whole padded message is rebuilt and compared."""
    size = (n.bit_length() + 7) // 8
    number = int.from_bytes(signature, "big")
    tail = SHA256_PREFIX + hashlib.sha256(message).digest()
    if len(signature) != size or number >= n or size < len(tail) + 11:
        return False
    return hmac.compare_digest(pow(number, e, n).to_bytes(size, "big"), b"\x00\x01" + b"\xff" * (size - len(tail) - 3) + b"\x00" + tail)


def fetch_keys():
    """{key id: (n, e)} from Google."""
    with urllib.request.urlopen(CERTS_URL, timeout=8) as answer:
        found = json.loads(answer.read())["keys"]
    keys = {k["kid"]: (int.from_bytes(_bytes(k["n"]), "big"), int.from_bytes(_bytes(k["e"]), "big")) for k in found if k.get("kty") == "RSA"}
    if not keys:
        raise ValueError("no keys")
    return keys


class Google:
    def __init__(self, client, fetch=fetch_keys):
        self.client, self._fetch, self._lock = client, fetch, threading.Lock()
        self._keys, self._at = {}, 0.0

    def _key(self, kid):
        with self._lock:
            age = time.time() - self._at
            if age > KEEP or (kid not in self._keys and age > RETRY):
                try:
                    self._keys, self._at = self._fetch(), time.time()
                except Exception:
                    log.warning("Google's sign-in keys could not be read", exc_info=True)
                    if kid not in self._keys:  # the old ones are still good if they have it
                        raise SignInError("Google sign-in is not answering. Please try again in a minute.", 503) from None
                    self._at = time.time() - KEEP + RETRY
            return self._keys.get(kid)

    def verify(self, token):
        """The person a token proves: {sub, email, name}. `sub` is Google's own number for the account and never changes."""
        bad = SignInError("Google sign-in did not work. Please try again.")
        try:
            if not isinstance(token, str) or len(token) > 8192:
                raise ValueError("size")
            head, body, signature = token.split(".")
            header, claims, raw = json.loads(_bytes(head)), json.loads(_bytes(body)), _bytes(signature)
            if header["alg"] != "RS256" or not isinstance(header["kid"], str) or not isinstance(claims, dict):
                raise ValueError("kind")
        except (ValueError, KeyError, TypeError, RecursionError):
            raise bad from None
        key = self._key(header["kid"])
        if not key or not signed(f"{head}.{body}".encode(), raw, *key):
            raise bad
        until, sub, email = claims.get("exp"), claims.get("sub"), claims.get("email")
        if (claims.get("iss") not in ISSUERS or claims.get("aud") != self.client or not isinstance(until, (int, float))
                or time.time() > until + LEEWAY or not isinstance(sub, str) or not sub):
            raise bad
        if claims.get("email_verified") not in (True, "true") or not isinstance(email, str) or "@" not in email:
            raise SignInError("This Google account has no confirmed email address. Please use another one.")
        name = " ".join(str(claims.get("name") or "").split())[:80]
        return {"sub": sub[:255], "email": email.strip().lower()[:254], "name": name or email.split("@")[0][:80]}


def from_environment():
    client = client_id()
    return Google(client) if client else None
