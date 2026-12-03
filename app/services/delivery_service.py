from app.errors import DeliveryConflictError, OrderNotFoundError, OrderPersistenceError
from app.schemas.delivery import DeliveryProgress, DeliveryRead
from app.services.order_service import order_repo, order_service_transition_with_delivery


# Each delivery action has a required delivery state and a corresponding order state.
DELIVERY_TRANSITIONS = {
    "out_for_delivery": ("pending", "out_for_delivery"),
    "completed": ("out_for_delivery", "delivered"),
}


def delivery_service_create(order_id: int) -> DeliveryRead:
    # Read the stored record because its delivery field is internal to order storage.
    order = order_repo.order_repo_get_by_id(order_id)
    if order is None:
        raise OrderNotFoundError(f"Order {order_id} was not found")
    if order["status"] != "ready":
        raise DeliveryConflictError("Only a ready order can have a delivery created")
    if order.get("delivery") is not None:
        raise DeliveryConflictError("This order already has a delivery")

    # Each order has one delivery slot, so its ID also identifies the delivery.
    delivery = DeliveryRead(
        delivery_id=order_id,
        order_id=order_id,
        status="pending",
        # Use the checkout snapshot so later profile edits cannot change the destination.
        delivery_address=order.get("delivery_address"),
    )
    # Adding the delivery leaves the order ready for the later dispatch step.
    try:
        saved = order_repo.order_repo_update(order_id, {"delivery": delivery.model_dump()})
    except OSError as error:
        raise OrderPersistenceError("Could not save the delivery") from error
    if saved is None:
        raise OrderNotFoundError(f"Order {order_id} was not found")
    return delivery


def delivery_service_get(order_id: int) -> DeliveryRead | None:
    record = _get_order(order_id).get("delivery")
    return DeliveryRead.model_validate(record) if record is not None else None


def delivery_service_assign_driver(order_id: int, driver_name: str) -> DeliveryRead:
    order = _get_order(order_id)
    delivery = _require_delivery(order)
    if order["status"] != "ready" or delivery.status != "pending":
        raise DeliveryConflictError("A driver can only be assigned before dispatch")

    updated = delivery.model_copy(update={"driver_name": driver_name})
    try:
        saved = order_repo.order_repo_update(order_id, {"delivery": updated.model_dump()})
    except OSError as error:
        raise OrderPersistenceError("Could not save the driver assignment") from error
    if saved is None:
        raise OrderNotFoundError(f"Order {order_id} was not found")
    return updated


def delivery_service_update_status(order_id: int, status: DeliveryProgress) -> DeliveryRead:
    order = _get_order(order_id)
    delivery = _require_delivery(order)
    required_status, new_order_status = DELIVERY_TRANSITIONS[status]
    if delivery.status != required_status:
        raise DeliveryConflictError(f"Delivery {delivery.delivery_id} cannot change from {delivery.status} to {status}")
    if status == "out_for_delivery" and not delivery.driver_name:
        raise DeliveryConflictError("Assign a driver before dispatching the delivery")

    updated = delivery.model_copy(update={"status": status})
    try:
        order_service_transition_with_delivery(order, new_order_status, updated.model_dump())
    except OSError as error:
        raise OrderPersistenceError("Could not save the delivery progress") from error
    return updated


def _get_order(order_id: int) -> dict:
    order = order_repo.order_repo_get_by_id(order_id)
    if order is None:
        raise OrderNotFoundError(f"Order {order_id} was not found")
    return order


def _require_delivery(order: dict) -> DeliveryRead:
    record = order.get("delivery")
    if record is None:
        raise DeliveryConflictError("Create a delivery for this order first")
    return DeliveryRead.model_validate(record)
