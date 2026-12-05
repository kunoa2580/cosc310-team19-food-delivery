from app.errors import DeliveryConflictError, OrderNotFoundError, OrderPersistenceError
from app.repositories.json_store import data_lock
from app.schemas.delivery import DeliveryProgress, DeliveryRead
from app.services.order_service import (
    get_order_record,
    order_repo,
    order_service_transition_with_delivery,
    require_order_delivery,
)


def delivery_service_create(order_id: int) -> DeliveryRead:
    with data_lock:
        order = get_order_record(order_id)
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
        return _save_delivery(order_id, delivery, "Could not save the delivery")


def delivery_service_get(order_id: int) -> DeliveryRead | None:
    record = get_order_record(order_id).get("delivery")
    return DeliveryRead.model_validate(record) if record is not None else None


def delivery_service_assign_driver(order_id: int, driver_name: str) -> DeliveryRead:
    with data_lock:
        order = get_order_record(order_id)
        delivery = require_order_delivery(order)
        if order["status"] != "ready" or delivery.status != "pending":
            raise DeliveryConflictError("A driver can only be assigned before dispatch")

        updated = delivery.model_copy(update={"driver_name": driver_name})
        return _save_delivery(order_id, updated, "Could not save the driver assignment")


def delivery_service_update_status(order_id: int, status: DeliveryProgress) -> DeliveryRead:
    return order_service_transition_with_delivery(order_id, status)


def _save_delivery(order_id: int, delivery: DeliveryRead, error_message: str) -> DeliveryRead:
    try:
        saved = order_repo.order_repo_update(order_id, {"delivery": delivery.model_dump()})
    except OSError as error:
        raise OrderPersistenceError(error_message) from error
    if saved is None:
        raise OrderNotFoundError(f"Order {order_id} was not found")
    return delivery
