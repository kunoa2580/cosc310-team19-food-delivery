from fastapi import APIRouter, Depends, HTTPException, status
from app.api import auth
from app.services.order_service import (
    order_service_cancel,
    order_service_checkout,
    order_service_get_by_id,
    order_service_get_by_customer,
    order_service_transition,
)
from app.errors import CheckoutAddressMissingError, CheckoutCustomerInactiveError, EmptyCartError, InvalidCartError, InvalidOrderTransitionError, OrderNotFoundError, OrderPersistenceError
from app.schemas.account import AccountRead
from app.schemas.order import OrderRead, OrderStatusUpdate
from app.services.account_service import Forbidden, get_account, require_owner

router = APIRouter()



# A restaurant account may only use orders of its own restaurants. Customers and admins are checked elsewhere.
def _require_restaurant_access(account: AccountRead, order: OrderRead) -> None:
    if account.role == "restaurant" and order.restaurant_id not in account.restaurant_ids:
        raise Forbidden("This order belongs to another restaurant")

    
# US1 Checkout: turn the customer's active cart into a saved order.
# Service errors are translated here: inactive customer -> 403, empty or invalid cart or no delivery address -> 400,
# order could not be saved -> 500.
# The signed-in customer must be the owner of customer_id: no session -> 401, another customer -> 403.
@router.post(
    "/customers/{customer_id}/checkout",
    status_code=status.HTTP_201_CREATED,
    summary="Check out the customer's active cart",
    description=(
        "Validates the customer, restaurant, cart and menu items, recalculates prices from the "
        "current menu, saves the order, and clears the cart only after the order is saved."
    ),
    responses={
        400: {"description": "Cart is empty, its restaurant or an item is unavailable or invalid, or the customer has no delivery address"},
        401: {"description": "Missing, invalid, or expired session"},
        403: {"description": "Customer account is deactivated, or customer_id belongs to another customer"},
        500: {"description": "The order could not be saved; the cart is unchanged and no order was created"},
    },
)
def order_route_checkout(customer_id: int, account: AccountRead = Depends(auth.customer)) -> OrderRead:
    require_owner(account, customer_id)
    try:
        order = order_service_checkout(customer_id)
    except CheckoutCustomerInactiveError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )
    except (EmptyCartError, InvalidCartError, CheckoutAddressMissingError) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except OrderPersistenceError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )
    return order

# US2 View one order: look up a saved order by its id.
# The owning customer, a restaurant account of the order's restaurant, or an admin may view it.
# No session -> 401, order does not exist -> 404, another customer or another restaurant -> 403.
@router.get(
    "/orders/{order_id}",
    status_code=status.HTTP_200_OK,
    summary="Get an order by id",
    description="Returns the order as saved at checkout, with the item names and prices at that time.",
    responses={
        401: {"description": "Missing, invalid, or expired session"},
        403: {"description": "The order belongs to another customer or another restaurant"},
        404: {"description": "Order not found"},
    },
)
def order_route_get_by_id(order_id: int, account: AccountRead = Depends(auth.current_account)) -> OrderRead:
    try:
        order = order_service_get_by_id(order_id)
    except OrderNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    if account.role == "customer":
        require_owner(account, order.customer_id)
    else:
        _require_restaurant_access(account, order)
    return order


# US3 Order history: list all orders placed by one customer (empty list if none).
# No session -> 401, customer does not exist -> 404, another customer's history -> 403.
@router.get(
    "/customers/{customer_id}/orders",
    status_code=status.HTTP_200_OK,
    summary="List a customer's orders",
    description="Returns all orders placed by the customer, or an empty list if there are none.",
    responses={
        401: {"description": "Missing, invalid, or expired session"},
        403: {"description": "customer_id belongs to another customer"},
        404: {"description": "Customer not found"},
    },
)
def order_route_get_by_customer(customer_id: int, account: AccountRead = Depends(auth.customer)) -> list[OrderRead]:
    get_account(customer_id)
    require_owner(account, customer_id)
    return order_service_get_by_customer(customer_id)




# Order lifecycle: a restaurant account (for its own restaurants) or an admin moves an order to its next status.
# No session -> 401, customer or another restaurant -> 403, order does not exist -> 404,
# change not allowed (or a status only the delivery workflow may set) -> 409, unknown status value -> 422.
@router.patch(
    "/orders/{order_id}/status",
    status_code=status.HTTP_200_OK,
    summary="Change the status of an order",
    description=(
        "Moves the order to the next status. Allowed changes: placed to confirmed, confirmed to preparing, "
        "preparing to ready. out_for_delivery and delivered are set only by the delivery workflow."
    ),
    responses={
        401: {"description": "Missing, invalid, or expired session"},
        403: {"description": "The account is a customer, or the order belongs to another restaurant"},
        404: {"description": "Order not found"},
        409: {"description": "The change is not allowed from the order's current status"},
    },
)
def order_route_update_status(
    order_id: int,
    payload: OrderStatusUpdate,
    account: AccountRead = Depends(auth.restaurant_or_admin),
) -> OrderRead:
    try:
        order = order_service_get_by_id(order_id)
    except OrderNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    _require_restaurant_access(account, order)
    try:
        return order_service_transition(order_id, payload.status)
    except InvalidOrderTransitionError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        )

    

# Order lifecycle: the customer cancels their own order while it is still placed or confirmed.
# No session -> 401, another customer's order -> 403, order does not exist -> 404,
# the order can no longer be cancelled (or is already cancelled) -> 409.
@router.post(
    "/orders/{order_id}/cancel",
    status_code=status.HTTP_200_OK,
    summary="Cancel an order",
    description="Cancels the customer's own order. Only orders that are placed or confirmed can be cancelled.",
    responses={
        401: {"description": "Missing, invalid, or expired session"},
        403: {"description": "The order belongs to another customer"},
        404: {"description": "Order not found"},
        409: {"description": "The order can no longer be cancelled"},
    },
)
def order_route_cancel(order_id: int, account: AccountRead = Depends(auth.customer)) -> OrderRead:
    try:
        return order_service_cancel(order_id, account.id)
    except OrderNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except InvalidOrderTransitionError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e),
        )