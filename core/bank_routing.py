"""Customer bank is taken from the linked account, never from a typed bank name."""

from __future__ import annotations

from database.models import Bank, BankAccount


def bank_for_customer(db, user_id: int) -> Bank:
    account = db.query(BankAccount).filter(BankAccount.user_id == user_id).one()
    return db.get(Bank, account.bank_id)
