"""Local HTTP security controls. No credentials or request bodies are logged."""
from collections import deque
from datetime import datetime, timezone
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import urlsplit

from fastapi.responses import JSONResponse

LOCAL_ORIGINS = frozenset({"http://127.0.0.1:8780", "http://localhost:8780",
                           "http://127.0.0.1:5173", "http://localhost:5173"})
MAX_JSON_BYTES = 1_200_000
SECURITY_LOG = logging.getLogger("grupo_franca.security")
class PrivateRotatingFileHandler(RotatingFileHandler):
    def doRollover(self):
        old = os.umask(0o077)
        try:
            super().doRollover()
            for index in range(1,self.backupCount+1):
                rotated = Path(f'{self.baseFilename}.{index}')
                if rotated.exists(): rotated.chmod(0o600)
        finally:
            os.umask(old)

if not SECURITY_LOG.handlers:
    # GF_SECURITY_LOG lets automated tests write elsewhere so synthetic events do
    # not bury the operator's real audit trail in diagnostics/security.log.
    override = os.getenv('GF_SECURITY_LOG')
    log_path = Path(override) if override else (
        Path(__file__).resolve().parent.parent / 'diagnostics' / 'security.log')
    log_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    prior_umask = os.umask(0o077)
    try:
        handler = PrivateRotatingFileHandler(log_path, maxBytes=2_000_000,
                                             backupCount=4, encoding='utf-8')
    finally:
        os.umask(prior_umask)
    log_path.chmod(0o600)
    handler.setFormatter(logging.Formatter('%(message)s'))
    SECURITY_LOG.addHandler(handler)
    SECURITY_LOG.setLevel(logging.INFO)
    SECURITY_LOG.propagate = False


class RateLimiter:
    """Small process-local ceiling; account lockout remains durable in SQLite."""
    def __init__(self):
        self.lock = threading.Lock()
        self.buckets = {}

    def check(self, key, limit, window):
        now = time.monotonic()
        with self.lock:
            if len(self.buckets) > 10000:
                self.buckets = {k: v for k, v in self.buckets.items() if v and v[-1] > now - 3600}
            bucket = self.buckets.setdefault(key, deque())
            while bucket and bucket[0] <= now - window:
                bucket.popleft()
            if len(bucket) >= limit:
                return max(1, int(window - (now - bucket[0]) + .999))
            bucket.append(now)
        return 0


limiter = RateLimiter()


def origin_allowed(value):
    if not value:
        return True
    try:
        parsed = urlsplit(value)
        return f"{parsed.scheme}://{parsed.netloc}" in LOCAL_ORIGINS and not parsed.username
    except ValueError:
        return False


def event(action, outcome, request, user_id=None):
    # IP and User-Agent are deliberately not stored; a short digest links bursts.
    remote = request.client.host if request.client else "unknown"
    SECURITY_LOG.info("security %s", json.dumps({
        "at": datetime.now(timezone.utc).isoformat(),
        "request_id": getattr(request.state, "request_id", ""),
        "action": action, "outcome": outcome, "user_id": user_id,
        "ip_hash": hashlib.sha256(remote.encode()).hexdigest()[:12],
    }, separators=(",", ":")))


def apply_headers(request, response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "microphone=(self), camera=(), geolocation=(), payment=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; font-src 'self' data:; "
        "connect-src 'self' ws://127.0.0.1:8780 ws://localhost:8780; "
        "media-src 'self' blob:; worker-src 'self' blob:; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    if request.url.scheme == "https" and request.url.hostname not in {"127.0.0.1", "localhost"}:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.url.path.startswith("/api/") or request.url.path == "/oauth/google/callback":
        response.headers["Cache-Control"] = "no-store"
    return response


def limited(request, scope, identity, limit, window):
    retry = limiter.check((scope, identity), limit, window)
    if not retry:
        return None
    event("rate_limit", "blocked", request)
    return JSONResponse({"error": "Muitas solicitações. Aguarde e tente novamente."}, 429,
                        headers={"Retry-After": str(retry)})


def client_key(request, database):
    remote = request.client.host if request.client else "unknown"
    return (str(database), remote)


def session_key(request, database):
    cookie = request.cookies.get("gf_session", "")
    return (str(database), hashlib.sha256(cookie.encode()).hexdigest())


def new_request_id():
    return secrets.token_hex(8)
