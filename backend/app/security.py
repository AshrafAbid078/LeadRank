import hashlib
import secrets
from threading import BoundedSemaphore

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError

COOKIE = "leadrank_session"
hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1, type=Type.ID)
_password_slots = BoundedSemaphore(2)
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))


def token() -> str:
    return secrets.token_urlsafe(32)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def csrf_token(session_token: str) -> str:
    return digest("leadrank-csrf-v1:" + session_token)


def hash_password(password: str) -> str:
    with _password_slots:
        return hasher.hash(password)


def verify_password(stored: str, password: str) -> bool:
    with _password_slots:
        try:
            return hasher.verify(stored, password)
        except VerificationError:
            return False
