from fastapi import APIRouter, Depends, HTTPException, Path, status
from pydantic import ValidationError

from app.api.auth import customer
from app.errors import (
    CartItemNotFoundError,
    CartNotFoundError,
    CartRestaurantMismatchError,
    MenuItemIsNotAvailableError,
    MenuItemNotFoundError,
    MenuItemRestaurantNotFoundError,
    RestaurantNotFoundError,
    RestaurantUnavailableError,
)
from app.repositories.shopping_cart_repository import ShoppingCartRepository
from app.schemas.account import AccountRead
from app.schemas.shopping_cart import ShoppingCartRead
from app.services.shopping_cart_service import shopping_cart_service

service = shopping_cart_service(ShoppingCartRepository())
router = APIRouter(tags=["Shopping Cart"], responses={
    401: {"description": "Missing, invalid, or expired session"},
    403: {"description": "Inactive account or wrong role"},
    404: {"description": "Account, cart item, or menu item not found"},
})


@router.post(
    "/cart/add/{restaurant_id}/{item_id}/{quantity}",
    status_code=status.HTTP_201_CREATED,
    response_model=ShoppingCartRead,
    summary="Add a menu item to the signed-in customer's cart",
    responses={
        400: {"description": "Cart already contains items from another restaurant"},
        409: {"description": "Restaurant or menu item is unavailable"},
    },
)
def add_item(
    restaurant_id: int,
    item_id: int,
    quantity: int = Path(gt=0),
    account: AccountRead = Depends(customer),
) -> ShoppingCartRead:
    try:
        return service.cart_add_item_to_cart_service(account.id, restaurant_id, item_id, quantity)
    except CartRestaurantMismatchError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
    except (
        MenuItemNotFoundError,
        MenuItemRestaurantNotFoundError,
        RestaurantNotFoundError,
        CartNotFoundError,
    ) as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    except (MenuItemIsNotAvailableError, RestaurantUnavailableError) as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(error)) from error
    except ValidationError as error:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="quantity entered equal or blow zero"
        ) from error


@router.patch(
    "/cart/edit/{item_id}/{quantity}",
    status_code=status.HTTP_200_OK,
    response_model=ShoppingCartRead,
    summary="Change the quantity of an item in the cart",
)
def edit_item(
    item_id: int, quantity: int = Path(gt=0), account: AccountRead = Depends(customer)
) -> ShoppingCartRead:
    try:
        return service.cart_edit_item_to_cart_service(account.id, item_id, quantity)
    except CartItemNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(error)) from error


@router.delete(
    "/cart/remove/{item_id}",
    status_code=status.HTTP_200_OK,
    response_model=ShoppingCartRead,
    summary="Remove a single item from the cart",
)
def remove_item(item_id: int, account: AccountRead = Depends(customer)) -> ShoppingCartRead:
    try:
        return service.cart_remove_item_from_cart_service(account.id, item_id)
    except CartItemNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(error)) from error


@router.delete(
    "/cart/clear/",
    status_code=status.HTTP_200_OK,
    response_model=ShoppingCartRead,
    summary="Remove every item from the cart",
)
def clear_cart(account: AccountRead = Depends(customer)) -> ShoppingCartRead:
    try:
        return service.cart_empty_items_service(account.id)
    except CartNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(error)) from error


@router.get(
    "/cart/view/",
    status_code=status.HTTP_200_OK,
    response_model=ShoppingCartRead,
    summary="Retrieve the signed-in customer's active cart",
)
def view_cart(account: AccountRead = Depends(customer)) -> ShoppingCartRead:
    try:
        return service.cart_view_by_customer_service(account.id)
    except CartNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(error)) from error


@router.get(
    "/cart/total",
    status_code=status.HTTP_200_OK,
    summary="Retrieve the backend calculated cart total for signed active customer",
)
def total_cart_price(account: AccountRead = Depends(customer)) -> dict:
    try:
        total_price = service.total_cart_price_service(account.id)
    except CartNotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    return {"message": f"Total price for cart of user {account.id}", "total_price": total_price}
