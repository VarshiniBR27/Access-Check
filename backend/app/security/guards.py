import time
from collections import defaultdict, deque
from functools import wraps

from flask import jsonify, request

from ..utils import ApiError, current_user
from .models import has_permission


class RateLimiter:
    def __init__(self, limit=60, window=60):
        self.limit = limit
        self.window = window
        self._hits = defaultdict(deque)

    def check(self, key):
        now = time.monotonic()
        hits = self._hits[key]
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        return True

    def reset(self):
        self._hits.clear()


auth_limiter = RateLimiter(limit=10, window=60)
sos_limiter = RateLimiter(limit=5, window=300)
write_limiter = RateLimiter(limit=120, window=60)


def permission_required(permission):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not has_permission(user, permission):
                raise ApiError("You do not have permission to perform this action.", 403)
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def rate_limited(limiter, key_prefix):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            from flask_jwt_extended import get_jwt_identity

            try:
                identity = get_jwt_identity()
            except RuntimeError:
                identity = None
            if identity is None:
                identity = request.remote_addr or "anonymous"
            if not limiter.check(f"{key_prefix}:{identity}"):
                return (
                    jsonify(
                        {
                            "error": "Too many requests. Please wait before trying again.",
                            "details": {"retry_after_seconds": limiter.window},
                        }
                    ),
                    429,
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator
