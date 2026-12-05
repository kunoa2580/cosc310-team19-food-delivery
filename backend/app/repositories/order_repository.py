from app.repositories.json_store import JsonStore


class OrderRepository:
    """Loads and saves orders in orders.json."""

    def __init__(self, data_path: str | None = None):
        self._store = JsonStore("orders.json", data_path)

    # US1 Checkout: save a new order. The id is the current largest id + 1,
    # so ids stay unique and keep increasing after a restart.
    def order_repo_create(self, record: dict) -> dict:
        orders = self._store.load()
        next_id = max((o["order_id"] for o in orders), default=0) + 1
        record = {**record, "order_id": next_id}
        orders.append(record)
        self._store.save(orders)
        return record

    # US2 View one order: find an order by id, or None if it does not exist.
    def order_repo_get_by_id(self, order_id: int) -> dict | None:
        for order in self._store.load():
            if order["order_id"] == order_id:
                return order
        return None
    
    # Order lifecycle: change fields of one saved order (used for status changes).
    # Returns the updated order, or None if the id does not exist.
    def order_repo_update(self, order_id: int, changes: dict) -> dict | None:
        orders = self._store.load()
        for order in orders:
            if order["order_id"] == order_id:
                order.update(changes)
                self._store.save(orders)
                return order
        return None
    
    # Compensation only: remove an order that was just saved, when clearing the cart failed afterwards.
    # Returns True if the order was removed, False if there was no such order.
    def order_repo_delete(self, order_id: int) -> bool:
        orders = self._store.load()
        remaining = [o for o in orders if o["order_id"] != order_id]
        if len(remaining) == len(orders):
            return False
        self._store.save(remaining)
        return True

    # US3 Order history: all orders of one customer, oldest first (empty list if none).
    def order_repo_list_by_customer(self, customer_id: int) -> list[dict]:
        return [o for o in self._store.load() if o["customer_id"] == customer_id]

    def order_repo_list_by_restaurant(self, restaurant_id: int) -> list[dict]:
        return [order for order in self._store.load() if order["restaurant_id"] == restaurant_id]

    def order_repo_has_reference(
        self, restaurant_id: int, item_id: int | None = None
    ) -> bool:
        for order in self._store.load():
            if order["restaurant_id"] != restaurant_id:
                continue
            if item_id is None or any(
                line["item_id"] == item_id for line in order["items"]
            ):
                return True
        return False

    def order_repo_list_all(self) -> list[dict]:
        return self._store.load()
