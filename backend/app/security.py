import time
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from .config import get_settings

ALGO = "HS256"


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode()[:72], hashed.encode())
    except ValueError:
        return False


def create_token(user_id: int, role: str) -> str:
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(minutes=s.access_token_minutes)
    return jwt.encode({"sub": str(user_id), "role": role, "exp": exp}, s.secret_key, algorithm=ALGO)


def decode_token(token: str) -> dict:
    return jwt.decode(token, get_settings().secret_key, algorithms=[ALGO])


class LoginLimiter:
    """Tiny in-memory brute-force guard: max N failures per key per window."""
    def __init__(self, max_fail=8, window=300):
        self.max_fail, self.window, self.fails = max_fail, window, {}

    def blocked(self, key: str) -> bool:
        now = time.time()
        self.fails[key] = [t for t in self.fails.get(key, []) if now - t < self.window]
        return len(self.fails[key]) >= self.max_fail

    def fail(self, key: str):
        self.fails.setdefault(key, []).append(time.time())

    def reset(self, key: str):
        self.fails.pop(key, None)


limiter = LoginLimiter()
