"""Trusted local provisioning: python -m app.provision_account."""
import argparse
from getpass import getpass
from pydantic import ValidationError

from app.errors import RestaurantNotFoundError
from app.schemas.account import PublicRegistration
from app.services.account_service import AccountError, register_public


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a trusted restaurant/admin account")
    parser.add_argument("--role", choices=["restaurant", "admin"], required=True)
    parser.add_argument("--user-id", "--email", required=True, help="Account sign-in identifier")
    parser.add_argument("--name", required=True)
    parser.add_argument("--restaurant-id", type=int, action="append", default=[])
    args = parser.parse_args()
    if len(args.restaurant_id) > 1:
        parser.error("An account can select one restaurant at registration.")
    password = getpass("Password (8-128 characters): ")
    if password != getpass("Confirm password: "):
        parser.error("Passwords do not match")
    try:
        registration = PublicRegistration(
            name=args.name,
            email=args.user_id,
            password=password,
            role=args.role,
            restaurant_id=args.restaurant_id[0] if args.restaurant_id else None,
        )
        account = register_public(registration)
    except ValidationError as error:
        parser.error(", ".join(detail["msg"] for detail in error.errors()))
    except (AccountError, RestaurantNotFoundError) as error:
        parser.error(str(error))
    print(f"Created {account.role} account {account.id}")


if __name__ == "__main__":
    main()
