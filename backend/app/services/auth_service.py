"""Auth use-cases. Routers handle HTTP + tokens; this layer owns the user rules
and raises typed domain errors."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, UnauthorizedError
from app.core.rate_limit import hit
from app.core.security import hash_password, verify_password
from app.infra.models import User

# Checked when the email is unknown, so the response time doesn't reveal which exist.
_DUMMY_HASH = hash_password("no-such-account")


def register(db: Session, email: str, password: str) -> User:
    email = email.strip().lower()
    exists = db.execute(select(User.id).where(User.email == email)).scalar_one_or_none()
    if exists is not None:
        raise ConflictError("An account with this email already exists.")
    user = User(email=email, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str, address: str) -> User:
    email = email.strip().lower()
    # Per address, so a stranger can't lock the owner out by guessing. The higher limit
    # for the account as a whole is for an attacker with many addresses.
    hit(f"rl:login:{email}:{address}", limit=20, window_seconds=900)
    hit(f"rl:login:{email}", limit=100, window_seconds=900)
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    password_ok = verify_password(user.password_hash if user else _DUMMY_HASH, password)
    if user is None or not password_ok:
        raise UnauthorizedError("Invalid email or password.")
    return user
