from datetime import datetime, timezone
from typing import get_args

from app.repositories.json_store import data_lock
from app.repositories.order_repository import OrderRepository
from app.repositories.shopping_cart_repository import ShoppingCartRepository
from app.schemas.delivery import DeliveryProgress, DeliveryRead
from app.schemas.order import CheckoutCart, CheckoutCartItem, OrderItemRead, OrderRead, OrderStatus, RestaurantOrderRead
from app.services.menu_item_service import menu_service_list
from app.services.restaurant_service import restaurant_service_get_by_id
from app.services.account_service import AccountNotFound, Forbidden, require_active_customer
from app.errors import (
    CartNotFoundError,
    CheckoutAddressMissingError,
    CheckoutCustomerInactiveError,
    DeliveryConflictError,
    EmptyCartError,
    InvalidCartError,
    InvalidOrderTransitionError,
    OrderNotFoundError,
    OrderPersistenceError,
    RestaurantNotFoundError,
)

# Order lifecycle: the order statuses and which status may follow which.
# delivered and cancelled are final. out_for_delivery and delivered can only be set by the delivery workflow.
ORDER_STATUSES = get_args(OrderStatus)
ALLOWED_TRANSITIONS = {
    "placed": {"confirmed", "cancelled"},
    "confirmed": {"preparing", "cancelled"},
    "preparing": {"ready"},
    "ready": {"out_for_delivery"},
    "out_for_delivery": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}
DELIVERY_TRANSITIONS = {
    "out_for_delivery": ("pending", "out_for_delivery"),
    "completed": ("out_for_delivery", "delivered"),
}
DELIVERY_ONLY_STATUSES = {order_status for _, order_status in DELIVERY_TRANSITIONS.values()}

order_repo = OrderRepository()
cart_repo = ShoppingCartRepository()


def _get_customer_details(customer_id: int) -> tuple[str, str | None]:
    """Return the customer's current name and delivery address, to be copied into the order."""
    account = require_active_customer(customer_id)
    return account.name, account.delivery_address


def _get_active_cart(customer_id: int) -> CheckoutCart:
    cart = cart_repo.cart_view_by_customer_repo(customer_id)
    if cart is None or not cart["items"]:
        raise EmptyCartError("Cannot check out an empty cart")

    restaurant_ids = {line["restaurant_id"] for line in cart["items"]}
    if len(restaurant_ids) > 1:
        raise InvalidCartError("Cart contains items from more than one restaurant")

    return CheckoutCart(
        restaurant_id=restaurant_ids.pop(),
        items=[
            CheckoutCartItem(item_id=line["item_id"], quantity=line["quantity"])
            for line in cart["items"]
        ],
    )


def _clear_cart(customer_id: int) -> None:
    if cart_repo.cart_empty_items_repo(customer_id) is None:
        raise CartNotFoundError(f"No cart for customer {customer_id}")


def _build_order_items(cart: CheckoutCart) -> list[OrderItemRead]:
    menu_items = {item.item_id: item for item in menu_service_list(cart.restaurant_id)}
    lines: list[OrderItemRead] = []
    for cart_item in cart.items:
        if cart_item.quantity <= 0:
            raise InvalidCartError(f"Invalid quantity for item {cart_item.item_id}")
        menu_item = menu_items.get(cart_item.item_id)
        if menu_item is None:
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


def _save_checkout(order: dict) -> OrderRead:
    try:
        record = order_repo.order_repo_create(order)
    except Exception as error:
        raise OrderPersistenceError(
            "Could not save the order. Your cart was not changed, please try again."
        ) from error

    try:
        _clear_cart(order["customer_id"])
    except Exception as clear_error:
        # Undo the saved order so retrying with the same cart cannot place it twice.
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


# US1 Checkout: turn the customer's active cart into a saved order.
# 1. Validate the customer, cart, restaurant, menu items and quantities (nothing is written yet).
# 2. Read names and prices from the current menu, never from the cart, and compute the total.
# 3. Save the order, and only then clear the cart, so a failed save never loses the cart.
def order_service_checkout(customer_id: int) -> OrderRead:
    with data_lock:
        try:
            customer_name, delivery_address = _get_customer_details(customer_id)
        except (AccountNotFound, Forbidden) as error:
            raise CheckoutCustomerInactiveError(f"Customer {customer_id} is not active") from error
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
        return _save_checkout({
            "customer_id": customer_id,
            "restaurant_id": cart.restaurant_id,
            "restaurant_name": restaurant.name,
            "items": [line.model_dump() for line in lines],
            "total": total,
            "status": "placed",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "customer_name": customer_name,
            "delivery_address": delivery_address,
        })


# US2 View one order: return a saved order, or raise OrderNotFoundError if the id does not exist.
def order_service_get_by_id(order_id: int) -> OrderRead:
    return OrderRead(**get_order_record(order_id))


def order_service_get_by_customer(customer_id: int) -> list[OrderRead]:
    records = order_repo.order_repo_list_by_customer(customer_id)
    return [OrderRead(**record) for record in records]


def order_service_get_by_restaurant(restaurant_id: int) -> list[RestaurantOrderRead]:
    orders = []
    for record in reversed(order_repo.order_repo_list_by_restaurant(restaurant_id)):
        delivery = record.get("delivery") or {}
        orders.append(RestaurantOrderRead(
            order_id=record["order_id"],
            status=record["status"],
            delivery_status=delivery.get("status"),
            driver_name=delivery.get("driver_name"),
        ))
    return orders


def order_service_transition(order_id: int, new_status: str) -> OrderRead:
    with data_lock:
        order = get_order_record(order_id)
        if new_status in DELIVERY_ONLY_STATUSES:
            raise InvalidOrderTransitionError(f"Status {new_status} can only be set by the delivery workflow")
        return _save_transition(order, new_status)


def order_service_cancel(order_id: int, customer_id: int) -> OrderRead:
    with data_lock:
        order = get_order_record(order_id)
        if order["customer_id"] != customer_id:
            raise Forbidden("This resource belongs to another customer")
        return _save_transition(order, "cancelled")


def order_service_transition_with_delivery(order_id: int, status: DeliveryProgress) -> DeliveryRead:
    with data_lock:
        order = get_order_record(order_id)
        delivery = require_order_delivery(order)
        previous_status, new_order_status = DELIVERY_TRANSITIONS[status]
        if delivery.status != previous_status:
            raise DeliveryConflictError(
                f"Delivery {delivery.delivery_id} cannot change from {delivery.status} to {status}"
            )
        if status == "out_for_delivery" and not delivery.driver_name:
            raise DeliveryConflictError("Assign a driver before dispatching the delivery")

        updated = delivery.model_copy(update={"status": status})
        _save_transition(order, new_order_status, updated)
        return updated


def get_order_record(order_id: int) -> dict:
    order = order_repo.order_repo_get_by_id(order_id)
    if order is None:
        raise OrderNotFoundError(f"Order {order_id} was not found")
    return order


def require_order_delivery(order: dict) -> DeliveryRead:
    record = order.get("delivery")
    if record is None:
        raise DeliveryConflictError("Create a delivery for this order first")
    return DeliveryRead.model_validate(record)


def _save_transition(order: dict, new_status: str, delivery: DeliveryRead | None = None) -> OrderRead:
    order_id = order["order_id"]
    current_status = order["status"]
    if new_status not in ALLOWED_TRANSITIONS.get(current_status, set()):
        raise InvalidOrderTransitionError(f"Order {order_id} cannot change from {current_status} to {new_status}")

    changes: dict = {"status": new_status}
    if delivery is not None:
        # Save both states in the same JSON write.
        changes["delivery"] = delivery.model_dump()
    try:
        updated = order_repo.order_repo_update(order_id, changes)
    except OSError as error:
        message = "Could not save the delivery progress" if delivery is not None else "Could not save the order status"
        raise OrderPersistenceError(message) from error
    if updated is None:
        raise OrderNotFoundError(f"Order {order_id} was not found")
    return OrderRead(**updated)
