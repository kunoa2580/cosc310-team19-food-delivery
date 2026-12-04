"""Account rules, password verification, and shared authorization policies."""
from app.errors import RestaurantNotFoundError
from app.repositories.account_repository import AccountRepository, account_lock
from app.repositories.restaurant_repository import RestaurantRepository
from app.schemas.account import AccountRead, MIN_PASSWORD_LENGTH, PublicRegistration, Registration
from app.schemas.restaurant import RestaurantOwnershipOption

repository = AccountRepository()
restaurant_repository = RestaurantRepository()
ACCOUNT_DEACTIVATED_MESSAGE = "Account is deactivated"


class AccountError(Exception):
    """Base domain error."""


class Unauthenticated(AccountError):
    pass


class Forbidden(AccountError):
    pass


class AccountConflict(AccountError):
    pass


class AccountNotFound(AccountError):
    pass


def register(payload: Registration) -> AccountRead:
    return create_account(payload)


def _claimed_restaurant_ids() -> set[int]:
    return {
        restaurant_id
        for account in repository.list_accounts()
        if account["role"] == "restaurant"
        for restaurant_id in account.get("restaurant_ids", [])
    }


def available_restaurants_for_owners() -> list[RestaurantOwnershipOption]:
    claimed = _claimed_restaurant_ids()
    return [
        RestaurantOwnershipOption(id=restaurant["id"], name=restaurant["name"])
        for restaurant in restaurant_repository.restaurant_repo_list()
        if restaurant["id"] not in claimed
    ]


def register_public(payload: PublicRegistration) -> AccountRead:
    registration = Registration.model_validate(payload.model_dump(exclude={"role", "restaurant_id"}))
    restaurant_id = payload.restaurant_id
    if restaurant_id is None:
        return create_account(registration, role=payload.role)

    # Keep the ownership check and account creation together so only one signup can claim the restaurant.
    with account_lock:
        if restaurant_repository.restaurant_repo_get_by_id(restaurant_id) is None:
            raise RestaurantNotFoundError("The selected restaurant was not found")
        if restaurant_id in _claimed_restaurant_ids():
            raise AccountConflict("The selected restaurant already has an owner")
        return create_account(registration, role=payload.role, restaurant_ids=[restaurant_id])


def create_account(payload: Registration, role: str = "customer",
                   restaurant_ids: list[int] | None = None) -> AccountRead:
    """Save an account with the role and restaurant assignments validated by the caller."""
    account = {**payload.model_dump(), "role": role,
               "is_active": True, "restaurant_ids": restaurant_ids or []}
    with account_lock:
        accounts = repository.list_accounts()
        if any(a["email"] == payload.email for a in accounts):
            raise AccountConflict("Email already registered")
        account["id"] = max((a["id"] for a in accounts), default=0) + 1
        public = AccountRead(**account)
        accounts.append(account)
        repository.save(accounts)
    return public


def assign_created_restaurant(account_id: int, restaurant_id: int) -> None:
    with account_lock:
        accounts = repository.list_accounts()
        account = next((entry for entry in accounts if entry["id"] == account_id), None)
        if account is None:
            raise AccountNotFound("Account not found")
        if account["role"] != "restaurant" or not account["is_active"]:
            raise Forbidden("Restaurant ownership requires an active restaurant account")
        account["restaurant_ids"] = [*account.get("restaurant_ids", []), restaurant_id]
        repository.save(accounts)


def get_account(account_id: int) -> AccountRead:
    account = repository.get(account_id)
    if account is None:
        raise AccountNotFound("Account not found")
    return AccountRead(**account)


def require_active_customer(customer_id: int) -> AccountRead:
    account = get_account(customer_id)
    require_role(account, "customer")
    return account


def require_role(account: AccountRead, role: str) -> None:
    # Reload state: a previously obtained identity must not bypass deactivation.
    current = get_account(account.id)
    if not current.is_active:
        raise Forbidden(ACCOUNT_DEACTIVATED_MESSAGE)
    if current.role != role:
        raise Forbidden("Account does not have the required role")


def require_owner(account: AccountRead, customer_id: int) -> None:
    require_role(account, "customer")
    if account.id != customer_id:
        raise Forbidden("This resource belongs to another customer")


def update_customer(customer_id: int, changes: dict) -> AccountRead:
    with account_lock:
        require_active_customer(customer_id)
        if not changes or set(changes) - {"name", "delivery_address", "is_active"}:
            raise Forbidden("Unsupported customer update")
        accounts = repository.list_accounts()
        account = next(a for a in accounts if a["id"] == customer_id)
        account.update(changes)
        repository.save(accounts)
        return AccountRead(**account)


def authenticate(user_id: str, password: str) -> AccountRead:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise Unauthenticated("Invalid user ID or password")

    normalized_user_id = user_id.strip().lower()
    account = next((entry for entry in repository.list_accounts()
                    if entry["email"] == normalized_user_id), None)
    if account is None or account.get("password") != password:
        raise Unauthenticated("Invalid user ID or password")
    if not account["is_active"]:
        raise Forbidden(ACCOUNT_DEACTIVATED_MESSAGE)
    return AccountRead(**account)



