"""HTTP adapters for shared account policies and opaque bearer sessions."""
from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.schemas import account
from app.schemas.account import AccountRead
from app.services.account_service import (
    ACCOUNT_DEACTIVATED_MESSAGE, Forbidden, Unauthenticated, AccountNotFound, get_account, require_role,
)
from app.services.session_service import sessions

bearer = HTTPBearer(auto_error=False)


def session_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if credentials is None:
        raise Unauthenticated("Sign in required")
    return credentials.credentials


def current_account(token: str = Depends(session_token)) -> AccountRead:
    session = sessions.get(token)
    try:
        account = get_account(session.account_id)
    except AccountNotFound as error:
        raise Unauthenticated("Sign in required") from error
    if not account.is_active:
        raise Forbidden(ACCOUNT_DEACTIVATED_MESSAGE)
    return account


def customer(account: AccountRead = Depends(current_account)) -> AccountRead:
    require_role(account, "customer")
    return account


def administrator(account: AccountRead = Depends(current_account)) -> AccountRead:
    require_role(account, "admin")
    return account

def reject_customer_edit(
    account: AccountRead = Depends(current_account),
) -> None:
    if account.role == "customer":
        raise Forbidden("Customers cannot edit restaurant or menu information.")

def restaurant_or_admin(account: AccountRead = Depends(current_account)) -> AccountRead:
    if account.role not in ("restaurant", "admin"):
        raise Forbidden("Account does not have the required role")
    return account

# restaurant owner could only access their own restaurant, admin could access any restaurant
def require_restaurant_access(account: AccountRead, restaurant_id: int) -> None:
    if account.role == "admin":
        return
    if account.role == "restaurant" and restaurant_id in account.restaurant_ids:
        return
    raise Forbidden("You do not manage this restaurant.")


def require_restaurant_editor(
    restaurant_id: int,
    account: AccountRead = Depends(restaurant_or_admin),
) -> AccountRead:
    require_restaurant_access(account, restaurant_id)
    return account


def require_menu_editor(
    restaurant_id: int,
    account: AccountRead = Depends(restaurant_or_admin),
) -> None:
    require_restaurant_access(account, restaurant_id)

# did not use yet 
def delivery_manager(account: AccountRead = Depends(current_account)) -> AccountRead:
    require_role(account, "delivery")
    return account

def delivery_or_admin(account: AccountRead = Depends(current_account)) -> AccountRead:
    if account.role not in ("delivery", "admin"):
        raise Forbidden("Account does not have the required role")
    return account