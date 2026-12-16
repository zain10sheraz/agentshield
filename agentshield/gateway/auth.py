"""Sign-in for the web UI: one account, signed session cookies, a login throttle.

The dashboard shows what the gateway decided (hashes and short previews, never raw text), so it is
behind a login. The checks API (`/scan`, `/check_call`, `/inspect_output`) is for agents and uses
API keys instead (`agentshield.gateway.security`); with no keys configured it is open, so keep such
a gateway on a trusted network.

* Credentials come from `DASHBOARD_USER` (default `admin`) and `DASHBOARD_PASSWORD`. If no password
  is set, a random one is generated and written to the gateway's log once at startup.
* A session is a cookie `user|expiry|HMAC-SHA256(secret, user|expiry)`. Only the standard library
  is used. `DASHBOARD_SECRET` fixes the signing key across restarts; unset, sessions end when the
  gateway restarts.
* Five wrong passwords from one address within a minute lock that address out until the minute
  is over.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import time
from collections.abc import Callable, Mapping

COOKIE = "agentshield_session"
SESSION_SECONDS = 12 * 3600


def _digest(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()


class Auth:
    def __init__(
        self,
        user: str,
        password: str,
        secret: str | None = None,
        ttl: int = SESSION_SECONDS,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if not password:
            raise ValueError("an empty password is not allowed")
        self.user = user
        self._password = _digest(password)
        self._key = (secret or secrets.token_urlsafe(32)).encode()
        self.ttl = ttl
        self._clock = clock

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> tuple[Auth, str | None]:
        """(auth, generated_password). The second item is None when the password was configured."""
        env = os.environ if env is None else env
        password = env.get("DASHBOARD_PASSWORD", "")
        generated = None if password else secrets.token_urlsafe(9)
        auth = cls(
            env.get("DASHBOARD_USER") or "admin",
            password or str(generated),
            env.get("DASHBOARD_SECRET") or None,
        )
        return auth, generated

    def check(self, user: str, password: str) -> bool:
        """Constant-time comparison of both fields (always evaluates both)."""
        same_user = hmac.compare_digest(_digest(user), _digest(self.user))
        same_pw = hmac.compare_digest(_digest(password), self._password)
        return same_user and same_pw

    def _sign(self, payload: str) -> str:
        mac = hmac.new(self._key, payload.encode(), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(mac).decode().rstrip("=")

    def issue(self) -> str:
        payload = f"{self.user}|{int(self._clock()) + self.ttl}"
        body = base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")
        return f"{body}.{self._sign(payload)}"

    def valid(self, token: str | None) -> bool:
        if not token or "." not in token:
            return False
        body, sig = token.rsplit(".", 1)
        try:
            payload = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)).decode()
            user, expiry = payload.split("|")
            fresh = int(expiry) > self._clock()
        except ValueError:
            return False
        good_sig = hmac.compare_digest(sig, self._sign(payload))
        return good_sig and fresh and hmac.compare_digest(user, self.user)


class LoginThrottle:
    """At most `limit` failed sign-ins per `window` seconds for each key (a client address)."""

    def __init__(
        self, limit: int = 5, window: float = 60.0, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.limit, self.window, self._clock = limit, window, clock
        self._fails: dict[str, list[float]] = {}

    def _recent(self, key: str) -> list[float]:
        now = self._clock()
        recent = [t for t in self._fails.get(key, []) if now - t < self.window]
        if recent:
            self._fails[key] = recent
        else:
            self._fails.pop(key, None)  # an address with no recent failure is not remembered
        return recent

    def allowed(self, key: str) -> bool:
        return len(self._recent(key)) < self.limit

    def fail(self, key: str) -> None:
        self._fails[key] = [*self._recent(key), self._clock()]

    def reset(self, key: str) -> None:
        self._fails.pop(key, None)
