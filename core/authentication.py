"""Password hashing and account registration."""

from __future__ import annotations

import hashlib
import re
import secrets

from config import PASSWORD_ITERATIONS
from core.activity import add_log
from core.authorization import AuthorizationError
from core.utils import money
from database.connection import db_session
from database.models import Bank, BankAccount, CustomerProfile, User

_USERNAME = re.compile(r"^[a-zA-Z0-9._]{3,40}$")


def hash_password(password: str, salt: str | None = None) -> str:
    if salt is None:
        salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PASSWORD_ITERATIONS)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PASSWORD_ITERATIONS)
    return secrets.compare_digest(check.hex(), digest)


def actor_dict(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "bank_id": user.bank_id,
        "phone": user.phone or "",
        "theme": user.theme or "dark",
    }


def get_actor(user_id: int) -> dict | None:
    with db_session() as db:
        user = db.get(User, user_id)
        if user is None or not user.is_active:
            return None
        return actor_dict(user)


def authenticate(username: str, password: str) -> dict | None:
    with db_session() as db:
        user = db.query(User).filter(User.username == username.strip()).one_or_none()
        if user is None or not user.is_active or not verify_password(password, user.password_hash):
            add_log(db, "LOGIN_FAILED", f"Failed sign-in for '{username.strip()[:40]}'")
            return None
        add_log(db, "LOGIN", f"{user.username} signed in", actor_id=user.id, bank_id=user.bank_id)
        return actor_dict(user)


def list_banks() -> list[dict]:
    with db_session() as db:
        rows = db.query(Bank).order_by(Bank.code).all()
        return [
            {"id": b.id, "code": b.code, "name": b.name, "email": b.email, "phone": b.phone, "address": b.address}
            for b in rows
        ]


def register_customer(payload: dict) -> dict:
    username = payload["username"].strip()
    email = payload["email"].strip().lower()
    full_name = payload["full_name"].strip()
    password = payload["password"]
    if not _USERNAME.match(username):
        raise ValueError("Username must be 3–40 characters and use letters, numbers, dots, or underscores.")
    if "@" not in email or len(email) > 120:
        raise ValueError("Enter a valid email address.")
    if len(full_name) < 3:
        raise ValueError("Enter the customer’s full name.")
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")
    if password != payload.get("confirm_password", password):
        raise ValueError("Passwords do not match.")
    start = int(payload["typical_hour_start"])
    end = int(payload["typical_hour_end"])
    if not 0 <= start <= 23 or not 0 <= end <= 23 or start >= end:
        raise ValueError("Typical hours must be a same-day range such as 10 to 19.")
    avg = money(payload["avg_amount"])
    if avg <= 0 or avg > 500000:
        raise ValueError("Average purchase amount must be between ₹1 and ₹500,000.")

    with db_session() as db:
        bank = db.get(Bank, int(payload["bank_id"]))
        if bank is None:
            raise ValueError("Select a bank.")
        if db.query(User).filter(User.username == username).first():
            raise ValueError("That username is already registered.")
        if db.query(User).filter(User.email == email).first():
            raise ValueError("That email is already registered.")
        user = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role="customer",
            bank_id=bank.id,
            full_name=full_name,
            phone=payload.get("phone", "").strip()[:40],
            theme="dark",
        )
        db.add(user)
        db.flush()
        db.add(
            CustomerProfile(
                user_id=user.id,
                avg_amount=avg,
                typical_hour_start=start,
                typical_hour_end=end,
                home_city=payload["home_city"].strip()[:80],
                usual_device=payload["usual_device"],
            )
        )
        account = BankAccount(
            user_id=user.id,
            bank_id=bank.id,
            account_number=f"{bank.code}{user.id:06d}",
            card_last4=f"{(user.id * 37) % 10000:04d}",
            status="ACTIVE",
        )
        db.add(account)
        add_log(db, "REGISTER", f"{username} linked {bank.code}", actor_id=user.id, bank_id=bank.id)
        db.flush()
        return actor_dict(user)


def update_profile(actor: dict, phone: str, home_city: str | None = None) -> dict:
    with db_session() as db:
        user = db.get(User, actor["id"])
        if user is None:
            raise AuthorizationError("Access denied.")
        user.phone = phone.strip()[:40]
        if user.role == "customer" and home_city is not None and user.profile is not None:
            if len(home_city.strip()) < 2:
                raise ValueError("Enter a home city.")
            user.profile.home_city = home_city.strip()[:80]
        add_log(db, "PROFILE_UPDATE", f"{user.username} updated profile", actor_id=user.id, bank_id=user.bank_id)
        return actor_dict(user)


def change_password(actor: dict, current: str, new_password: str) -> None:
    if len(new_password) < 8:
        raise ValueError("New password must be at least 8 characters.")
    with db_session() as db:
        user = db.get(User, actor["id"])
        if user is None or not verify_password(current, user.password_hash):
            raise ValueError("Current password is incorrect.")
        user.password_hash = hash_password(new_password)
        add_log(db, "PASSWORD_CHANGE", f"{user.username} changed password", actor_id=user.id, bank_id=user.bank_id)


def set_theme(actor: dict, theme: str) -> None:
    if theme not in {"light", "dark"}:
        raise ValueError("Unknown theme.")
    with db_session() as db:
        user = db.get(User, actor["id"])
        if user is None:
            raise AuthorizationError("Access denied.")
        user.theme = theme


def customer_context(actor: dict) -> dict:
    if actor["role"] != "customer":
        raise AuthorizationError("Access denied.")
    with db_session() as db:
        user = db.get(User, actor["id"])
        account = user.account
        bank = account.bank
        profile = user.profile
        return {
            "full_name": user.full_name,
            "username": user.username,
            "email": user.email,
            "phone": user.phone,
            "bank_id": bank.id,
            "bank_code": bank.code,
            "bank_name": bank.name,
            "bank_email": bank.email,
            "bank_phone": bank.phone,
            "account_number": account.account_number,
            "card_last4": account.card_last4,
            "account_status": account.status,
            "avg_amount": float(profile.avg_amount),
            "typical_hour_start": profile.typical_hour_start,
            "typical_hour_end": profile.typical_hour_end,
            "home_city": profile.home_city,
            "usual_device": profile.usual_device,
        }
