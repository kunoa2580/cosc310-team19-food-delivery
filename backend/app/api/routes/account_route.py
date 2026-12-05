"""Customer self-service and session endpoints."""
from fastapi import APIRouter, Depends, HTTPException, Response
from app.api.auth import current_account, customer, session_token
from app.errors import RestaurantNotFoundError
from app.schemas.account import AccountRead, Login, ProfileUpdate, AddressUpdate
from app.schemas.account import LoginRead, PublicRegistration, SessionRead
from app.schemas.restaurant import RestaurantOwnershipOption
from app.services import account_service as service
from app.services.session_service import sessions, SESSION_SECONDS

router = APIRouter(tags=["Accounts"])

SESSION_RESPONSES = {
    401: {"description": "Missing, invalid, or expired session"},
    403: {"description": "Account is deactivated"},
}
CUSTOMER_RESPONSES = {
    **SESSION_RESPONSES,
    403: {"description": "Account is deactivated or is not a customer account"},
}
INVALID_REQUEST = {"description": "Invalid request fields. Input values are not echoed."}


@router.post(
    "/auth/register",
    response_model=AccountRead,
    status_code=201,
    responses={
        404: {"description": "The selected restaurant was not found"},
        409: {"description": "The email is already registered or the restaurant already has an owner"},
        422: INVALID_REQUEST,
    },
    summary="Register a customer, restaurant, or admin account",
    description=(
        "Anyone can register with the admin role and receive administrator permissions. "
        "Restaurant owners can select an unassigned restaurant or create one later."
    ),
)
def register_public_account(body: PublicRegistration) -> AccountRead:
    try:
        return service.register_public(body)
    except RestaurantNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/auth/available-restaurants", summary="List unassigned restaurants for owner registration")
def available_restaurants() -> list[RestaurantOwnershipOption]:
    return service.available_restaurants_for_owners()


@router.post(
    "/auth/login",
    response_model=LoginRead,
    responses={
        401: {"description": "Invalid user ID or password"},
        403: {"description": "Account is deactivated"},
        422: INVALID_REQUEST,
    },
    summary="Sign in and receive an opaque bearer session token",
)
def login(body: Login, response: Response) -> dict:
    account = service.authenticate(body.email, body.password)
    token, session = sessions.create(account.id)
    response.headers["Cache-Control"] = "no-store"
    return {"account": account.model_dump(), "access_token": token,
            "token_type": "bearer", "expires_in": SESSION_SECONDS}


@router.get(
    "/auth/session", response_model=SessionRead, responses=SESSION_RESPONSES, summary="Retrieve the signed-in account"
)
def session_info(response: Response,
                 account: AccountRead = Depends(current_account)) -> dict:
    response.headers["Cache-Control"] = "no-store"
    return {"account": account.model_dump()}


@router.post("/auth/logout", status_code=204, responses=SESSION_RESPONSES, summary="Revoke the current session")
def logout(token: str = Depends(session_token),
           account: AccountRead = Depends(current_account)) -> None:
    sessions.remove(token)


@router.get(
    "/customers/me", response_model=AccountRead, responses=CUSTOMER_RESPONSES, summary="View your customer profile"
)
def profile(account: AccountRead = Depends(customer)) -> AccountRead:
    return account


@router.patch(
    "/customers/me",
    response_model=AccountRead,
    responses={**CUSTOMER_RESPONSES, 422: INVALID_REQUEST},
    summary="Update your name",
)
def update_profile(body: ProfileUpdate, account: AccountRead = Depends(customer)) -> AccountRead:
    return service.update_customer(account.id, body.model_dump())


@router.put(
    "/customers/me/address",
    response_model=AccountRead,
    responses={**CUSTOMER_RESPONSES, 422: INVALID_REQUEST},
    summary="Update your delivery address",
)
def update_address(body: AddressUpdate, account: AccountRead = Depends(customer)) -> AccountRead:
    return service.update_customer(account.id, body.model_dump())


@router.delete(
    "/customers/me", status_code=204, responses=CUSTOMER_RESPONSES, summary="Deactivate without deleting historical identity"
)
def deactivate(account: AccountRead = Depends(customer)) -> None:
    service.update_customer(account.id, {"is_active": False})
    sessions.revoke_for_deactivation(account.id)



