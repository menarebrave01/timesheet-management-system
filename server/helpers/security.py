import os
import secrets
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from dotenv import load_dotenv

load_dotenv()

ACCESS_TOKEN_SECRET = os.getenv("ACCESS_TOKEN_SECRET", "dev_access_secret_change_me")
REFRESH_TOKEN_SECRET = os.getenv("REFRESH_TOKEN_SECRET", "dev_refresh_secret_change_me")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
ALGORITHM = "HS256"


def hash_secret(plain_text: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain_text.encode("utf-8"), salt).decode("utf-8")


def verify_secret(plain_text: str, hashed_text: str) -> bool:
    if not plain_text or not hashed_text:
        return False
    return bcrypt.checkpw(plain_text.encode("utf-8"), hashed_text.encode("utf-8"))


def generate_recovery_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def create_access_token(user_id: int, role: str) -> tuple[str, datetime]:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "exp": expires_at,
    }
    token = jwt.encode(payload, ACCESS_TOKEN_SECRET, algorithm=ALGORITHM)
    return token, expires_at


def create_refresh_token(user_id: int, role: str) -> tuple[str, datetime]:
    expires_at = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "refresh",
        "exp": expires_at,
    }
    token = jwt.encode(payload, REFRESH_TOKEN_SECRET, algorithm=ALGORITHM)
    return token, expires_at


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, ACCESS_TOKEN_SECRET, algorithms=[ALGORITHM])


def decode_refresh_token(token: str) -> dict:
    return jwt.decode(token, REFRESH_TOKEN_SECRET, algorithms=[ALGORITHM])
