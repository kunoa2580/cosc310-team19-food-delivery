from datetime import datetime, timezone

from app.repositories.order_repository import OrderRepository
from app.repositories.shopping_cart_repository import ShoppingCartRepository
from app.schemas.order import CheckoutCart, CheckoutCartItem, OrderItemRead, OrderRead
from app.services.menu_item_service import menu_service_get_by_id
from app.services.restaurant_service import restaurant_service_get_by_id
from app.services.account_service import AccountNotFound, Forbidden, require_active_customer
from app.services.shopping_cart_service import shopping_cart_service
from app.errors import (
    CartNotFoundError,
    CheckoutAddressMissingError,
    CheckoutCustomerInactiveError,
    EmptyCartError,
    InvalidCartError,
    InvalidOrderTransitionError,
    MenuItemNotFoundError,
    OrderNotFoundError,
    OrderPersistenceError,
    RestaurantNotFoundError,
    ResourceInUseError
)

# Order lifecycle: the order statuses and which status may follow which.
# delivered and cancelled are final. out_for_delivery and delivered can only be set by the delivery workflow.
ORDER_STATUSES = ("placed", "confirmed", "preparing", "ready", "out_for_delivery", "delivered", "cancelled")
ALLOWED_TRANSITIONS = {
    "placed": {"confirmed", "cancelled"},
    "confirmed": {"preparing", "cancelled"},
    "preparing": {"ready"},
    "ready": {"out_for_delivery"},
    "out_for_delivery": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}
DELIVERY_ONLY_STATUSES = {"out_for_delivery", "delivered"}

order_repo = OrderRepository()
cart_service = shopping_cart_service(ShoppingCartRepository())


def _customer_is_active(customer_id: int) -> bool:
    """Return True only if the account exists, is a customer, and is active."""
    try:
        require_active_customer(customer_id)
    except (AccountNotFound, Forbidden):
        return False
    return True

#M3
def _get_customer_details(customer_id: int) -> tuple[str, str | None]:
    """Return the customer's current name and delivery address, to be copied into the order."""
    account = require_active_customer(customer_id)
    return account.name, account.delivery_address

def _get_active_cart(customer_id: int) -> CheckoutCart:
    try:
        cart = cart_service.cart_view_by_customer_service(customer_id)
    except CartNotFoundError:
        raise EmptyCartError("Cannot check out an empty cart")

    if not cart.items:
        raise EmptyCartError("Cannot check out an empty cart")

    restaurant_ids = {line.restaurant_id for line in cart.items}
    if len(restaurant_ids) > 1:
        raise InvalidCartError("Cart contains items from more than one restaurant")

    return CheckoutCart(
        restaurant_id=restaurant_ids.pop(),
        items=[CheckoutCartItem(item_id=line.item_id, quantity=line.quantity) for line in cart.items],
    )


def _clear_cart(customer_id: int) -> None:
    cart_service.cart_empty_items_service(customer_id)


def _build_order_items(cart: CheckoutCart) -> list[OrderItemRead]:
    lines: list[OrderItemRead] = []
    for cart_item in cart.items:
        if cart_item.quantity <= 0:
            raise InvalidCartError(f"Invalid quantity for item {cart_item.item_id}")
        try:
            menu_item = menu_service_get_by_id(cart.restaurant_id, cart_item.item_id)
        except MenuItemNotFoundError:
            raise InvalidCartError(f"Item {cart_item.item_id} no longer exists")
        if not menu_item.availability:
            raise InvalidCartError(f"Item {cart_item.item_id} is not available")
        # Copy the name and price into the order so later menu changes do not alter it.
        lines.append(
            OrderItemRead(
                item_id=menu_item.item_id,
                name=menu_item.name,
                unit_price=menu_item.price,
                quantity=cart_item.quantity,
            )
        )
    return lines


# US1 Checkout: turn the customer's active cart into a saved order.
# 1. Validate the customer, cart, restaurant, menu items and quantities (nothing is written yet).
# 2. Read names and prices from the current menu, never from the cart, and compute the total.
# 3. Save the order, and only then clear the cart, so a failed save never loses the cart.
def order_service_checkout(customer_id: int) -> OrderRead:
    if not _customer_is_active(customer_id):
        raise CheckoutCustomerInactiveError(f"Customer {customer_id} is not active")
    
    customer_name, delivery_address = _get_customer_details(customer_id)
    if not delivery_address:
        raise CheckoutAddressMissingError("Add a delivery address before checking out")

    cart = _get_active_cart(customer_id)
    if not cart.items:
        raise EmptyCartError("Cannot check out an empty cart")

    try:
        restaurant = restaurant_service_get_by_id(cart.restaurant_id)
    except RestaurantNotFoundError:
        raise InvalidCartError(f"Restaurant {cart.restaurant_id} no longer exists")
    if not restaurant.availability:
        raise InvalidCartError(f"Restaurant {cart.restaurant_id} is not available")

    lines = _build_order_items(cart)
    total = round(sum(line.unit_price * line.quantity for line in lines), 2)
    # If saving fails for any reason, report one clear error. Nothing below runs,
    # so the cart is not cleared and no order is returned.
    try:
        record = order_repo.order_repo_create(
            {
                "customer_id": customer_id,
                "restaurant_id": cart.restaurant_id,
                "restaurant_name": restaurant.name,
                "items": [line.model_dump() for line in lines],
                "total": total,
                "status": "placed",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "customer_name": customer_name,
                "delivery_address": delivery_address,
            }
        )
    except Exception as e:
        raise OrderPersistenceError("Could not save the order. Your cart was not changed, please try again.") from e

    # The order is saved but the cart could not be cleared. Remove the order again,
    # so the customer is not left with both a saved order and a full cart (a double order).
    try:
        _clear_cart(customer_id)
    except Exception as clear_error:
        try:
            order_repo.order_repo_delete(record["order_id"])
        except Exception as delete_error:
            raise OrderPersistenceError(
                "The order was saved but the cart could not be cleared, and the order could not be removed. "
                "The outcome is uncertain: please check your order history before trying again."
            ) from delete_error
        raise OrderPersistenceError(
            "Could not clear the cart, so the order was not placed. Your cart was not changed, please try again."
        ) from clear_error
    return OrderRead(**record)


# US2 View one order: return a saved order, or raise OrderNotFoundError if the id does not exist.
def order_service_get_by_id(order_id: int) -> OrderRead:
    record = order_repo.order_repo_get_by_id(order_id)
    if record is None:
        raise OrderNotFoundError(f"Order {order_id} was not found")
    return OrderRead(**record)


# US3 Order history: all orders of one customer. No orders is not an error, so it returns [].
def order_service_get_by_customer(customer_id: int) -> list[OrderRead]:
    records = order_repo.order_repo_list_by_customer(customer_id)
    return [OrderRead(**record) for record in records]



def order_service_transition(order_id: int, new_status: str, source: str = "staff") -> OrderRead:
    order = order_repo.order_repo_get_by_id(order_id)
    if order is None:
        raise OrderNotFoundError(f"Order {order_id} was not found")

    if new_status in DELIVERY_ONLY_STATUSES and source != "delivery":
        raise InvalidOrderTransitionError(f"Status {new_status} can only be set by the delivery workflow")

    current_status = order["status"]
    if new_status not in ALLOWED_TRANSITIONS.get(current_status, set()):
        raise InvalidOrderTransitionError(
            f"Order {order_id} cannot change from {current_status} to {new_status}"
        )

    updated = order_repo.order_repo_update(order_id, {"status": new_status})
    return OrderRead(**updated)



# Order lifecycle: a customer cancels their own order. Only placed and confirmed orders can be cancelled,
# because the transition table does not allow cancelled from any later status.
# Raises OrderNotFoundError, Forbidden (another customer's order) or InvalidOrderTransitionError.
def order_service_cancel(order_id: int, customer_id: int) -> OrderRead:
    order = order_repo.order_repo_get_by_id(order_id)
    if order is None:
        raise OrderNotFoundError(f"Order {order_id} was not found")
    if order["customer_id"] != customer_id:
        raise Forbidden("This resource belongs to another customer")
    return order_service_transition(order_id, "cancelled")


def order_service_transition_with_delivery(order: dict, new_status: str, delivery: dict) -> None:
    current_status = order["status"]
    order_id = order["order_id"]
    if new_status not in DELIVERY_ONLY_STATUSES or new_status not in ALLOWED_TRANSITIONS.get(current_status, set()):
        raise InvalidOrderTransitionError(f"Order {order_id} cannot change from {current_status} to {new_status}")

    # A single repository update keeps the order and delivery states together on disk.
    updated = order_repo.order_repo_update(order_id, {"status": new_status, "delivery": delivery})
    if updated is None:
        raise OrderNotFoundError(f"Order {order_id} was not found")
