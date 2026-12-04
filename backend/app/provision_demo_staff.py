"""Provision the two staff accounts used by the quick sign-in buttons."""

import json
from pathlib import Path

from app.errors import RestaurantNotFoundError
from app.schemas.account import PublicRegistration
from app.services.account_service import AccountConflict, AccountError, authenticate, register_public


DEMO_ACCOUNTS_FILE = Path(__file__).resolve().parents[2] / "frontend" / "public" / "demo-accounts.json"


def main() -> None:
    accounts = json.loads(DEMO_ACCOUNTS_FILE.read_text(encoding="utf-8"))
    for role in ("restaurant", "admin"):
        registration = PublicRegistration(role=role, **accounts[role])
        try:
            register_public(registration)
        except RestaurantNotFoundError as error:
            raise SystemExit(str(error)) from error
        except AccountConflict as conflict:
            # Reuse an existing demo account only if it has the expected access.
            try:
                existing = authenticate(registration.email, registration.password)
            except AccountError:
                raise SystemExit(str(conflict)) from conflict
            if existing.role != role or (
                registration.restaurant_id is not None
                and registration.restaurant_id not in existing.restaurant_ids
            ):
                raise SystemExit(f"{registration.email} has different role or restaurant assignments.")
        print(f"{registration.name} is ready.")


if __name__ == "__main__":
    main()
