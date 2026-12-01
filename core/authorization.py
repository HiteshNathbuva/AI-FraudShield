"""Role checks. Record access is enforced again inside each service query."""

from __future__ import annotations


class AuthorizationError(PermissionError):
    """Raised when a user reaches outside their bank or customer scope."""


def require_role(actor: dict, *roles: str) -> None:
    if actor.get("role") not in roles:
        raise AuthorizationError("Access denied.")


def enforce_bank(actor: dict, bank_id: int) -> None:
    require_role(actor, "bank_staff", "admin")
    if actor["role"] == "bank_staff" and actor["bank_id"] != bank_id:
        raise AuthorizationError("Access denied.")
