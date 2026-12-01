"""Demo banks, people, and a small scored transaction history."""

from __future__ import annotations

import random
from datetime import timedelta

from config import DEMO_PASSWORD
from core.authentication import hash_password
from core.utils import IST, utcnow
from database.connection import db_session, init_db
from database.models import Bank, BankAccount, CustomerProfile, User
from datetime import datetime, timezone


BANKS = [
    ("BANK001", "National Trust Bank", "support@nationaltrust.demo", "1800-100-0001", "Nariman Point, Mumbai"),
    ("BANK002", "Unity Finance Bank", "support@unityfinance.demo", "1800-100-0002", "Connaught Place, New Delhi"),
    ("BANK003", "People's Digital Bank", "support@peoplesdigital.demo", "1800-100-0003", "MG Road, Bengaluru"),
]

CUSTOMERS = [
    ("priya.nair", "Priya Nair", "priya.nair@demo.local", "9800000001", "BANK001", 1800, 10, 19, "Mumbai", "Mobile App", "4412"),
    ("arjun.mehta", "Arjun Mehta", "arjun.mehta@demo.local", "9800000002", "BANK002", 12000, 11, 20, "Delhi", "Web", "5523"),
    ("sneha.rao", "Sneha Rao", "sneha.rao@demo.local", "9800000003", "BANK003", 3500, 8, 18, "Bengaluru", "Mobile App", "6634"),
]

STAFF = [
    ("meera.iyer", "Meera Iyer", "meera.iyer@nationaltrust.demo", "BANK001"),
    ("rohit.kapoor", "Rohit Kapoor", "rohit.kapoor@unityfinance.demo", "BANK002"),
    ("ananya.das", "Ananya Das", "ananya.das@peoplesdigital.demo", "BANK003"),
]


def seed_if_empty() -> bool:
    init_db()
    with db_session() as db:
        if db.query(User).count():
            return False
        codes = {}
        for code, name, email, phone, address in BANKS:
            bank = Bank(code=code, name=name, email=email, phone=phone, address=address)
            db.add(bank)
            db.flush()
            codes[code] = bank.id
        password = hash_password(DEMO_PASSWORD)
        customers = {}
        for username, name, email, phone, code, avg, start, end, city, device, last4 in CUSTOMERS:
            user = User(
                username=username,
                email=email,
                password_hash=password,
                role="customer",
                bank_id=codes[code],
                full_name=name,
                phone=phone,
            )
            db.add(user)
            db.flush()
            db.add(
                CustomerProfile(
                    user_id=user.id,
                    avg_amount=avg,
                    typical_hour_start=start,
                    typical_hour_end=end,
                    home_city=city,
                    usual_device=device,
                )
            )
            db.add(
                BankAccount(
                    user_id=user.id,
                    bank_id=codes[code],
                    account_number=f"{code}000{user.id:04d}",
                    card_last4=last4,
                    status="ACTIVE",
                )
            )
            customers[username] = user.id
        for username, name, email, code in STAFF:
            db.add(
                User(
                    username=username,
                    email=email,
                    password_hash=password,
                    role="bank_staff",
                    bank_id=codes[code],
                    full_name=name,
                    phone="1800-100-0099",
                )
            )
        db.add(
            User(
                username="platform.admin",
                email="admin@fraudshield.demo",
                password_hash=password,
                role="admin",
                bank_id=None,
                full_name="Platform Admin",
                phone="1800-100-0000",
            )
        )
        ids = dict(customers)
    from ml.train import ensure_model

    ensure_model()
    _history(ids)
    return True


def _history(ids: dict) -> None:
    from core.authentication import get_actor
    from core.complaint_engine import submit_complaint
    from core.transaction_engine import create_transaction

    rng = random.Random(7)
    catalog = [
        ("Groceries", "Daily Basket", "Weekly groceries"),
        ("Food", "City Cafe", "Restaurant bill"),
        ("Fuel", "Highway Fuel", "Fuel"),
        ("Pharmacy", "Care Pharmacy", "Medicines"),
    ]
    profiles = {row[0]: row for row in CUSTOMERS}
    for username, user_id in ids.items():
        spec = profiles[username]
        city = spec[8]
        device = spec[9]
        avg = spec[5]
        hour = spec[6] + 2
        for day in range(1, 8):
            category, merchant, product = catalog[rng.randrange(len(catalog))]
            create_transaction(
                user_id,
                amount=round(avg * rng.uniform(0.55, 1.35), 2),
                merchant_category=category,
                merchant_name=merchant,
                product_name=product,
                location=city,
                device_type=device,
                ground_truth="NORMAL",
                when=_ist_days_ago(day, hour),
                detected_at=_ist_days_ago(day, hour),
                source="history",
            )
    create_transaction(
        ids["priya.nair"],
        amount=75000,
        merchant_category="Electronics",
        merchant_name="Tech Store",
        product_name="Laptop",
        location="Delhi",
        device_type="New Device",
        ground_truth="FRAUD",
        when=_ist_days_ago(0, 2),
        detected_at=utcnow(),
        source="customer",
    )
    disputed = create_transaction(
        ids["arjun.mehta"],
        amount=2400,
        merchant_category="Shopping",
        merchant_name="Bazaar Lane",
        product_name="Apparel",
        location="Delhi",
        device_type="Web",
        ground_truth="NORMAL",
        when=_ist_days_ago(1, 15),
        detected_at=_ist_days_ago(1, 15),
        source="history",
    )
    submit_complaint(
        get_actor(ids["arjun.mehta"]),
        disputed["id"],
        "Unauthorized transaction",
        "I do not recognize this apparel charge. Please route it to my bank.",
        "No receipt or delivery at my address.",
    )
    create_transaction(
        ids["sneha.rao"],
        amount=89000,
        merchant_category="Travel",
        merchant_name="Skyline Travel",
        product_name="Flight ticket",
        location="Overseas",
        device_type="New Device",
        ground_truth="FRAUD",
        when=_ist_days_ago(3, 1),
        detected_at=_ist_days_ago(3, 1),
        source="history",
        resolution="no_response",
    )


def _ist_days_ago(days: int, hour: int):
    local_now = datetime.now(IST)
    local = local_now.replace(hour=hour, minute=20, second=0, microsecond=0) - timedelta(days=days)
    if days == 0 and local > local_now:
        local -= timedelta(days=1)
    return local.astimezone(timezone.utc).replace(tzinfo=None)


if __name__ == "__main__":
    created = seed_if_empty()
    print("seeded" if created else "already seeded")
