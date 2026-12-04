"""Provision the two staff accounts used by the quick sign-in buttons."""

import json
from pathlib import Path

from app.repositories.restaurant_repository import RestaurantRepository
from app.schemas.account import Registration
from app.services.account_service import AccountConflict, AccountError, authenticate, create_account


DEMO_RESTAURANT_ID = 1
DEMO_STAFF_FILE = Path(__file__).with_name("frontend") / "demo-staff.json"


def main() -> None:
    if RestaurantRepository().restaurant_repo_get_by_id(DEMO_RESTAURANT_ID) is None:
        raise SystemExit(f"Demo restaurant #{DEMO_RESTAURANT_ID} is missing from the data directory.")

    credentials = json.loads(DEMO_STAFF_FILE.read_text(encoding="utf-8"))
    for role, name, restaurant_ids in (
        ("restaurant", "Demo Restaurant Owner", [DEMO_RESTAURANT_ID]),
        ("admin", "Demo Admin", []),
    ):
        registration = Registration(name=name, **credentials[role])
        try:
            create_account(registration, role=role, restaurant_ids=restaurant_ids)
        except AccountConflict:
            # A second setup run reuses the account without changing its password or permissions.
            try:
                existing = authenticate(registration.email, registration.password)
            except AccountError as error:
                raise SystemExit(f"Could not sign in as {registration.email}: {error}") from error
            if existing.role != role or existing.restaurant_ids != restaurant_ids:
                raise SystemExit(f"{registration.email} has different role or restaurant assignments.")
        print(f"{name} is ready.")


if __name__ == "__main__":
    main()
