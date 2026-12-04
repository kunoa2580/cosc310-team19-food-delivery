import json

from app.repositories.json_store import JsonStore


class ShoppingCartRepository:
    """Load carts from JSON and replace the saved file after a successful write."""

    def __init__(self, data_path: str | None = None):
        self._store = JsonStore("shopping_cart.json", data_path)

    def _load(self) -> list[dict]:
        path = self._store.path()
        if not path.exists():
            return []
        with path.open(encoding="utf-8") as source:
            return json.load(source)

    def _save(self, records: list[dict]) -> None:
        self._store.save(records)

    def cart_repo_get_create_cart(self, customer_id: int) -> bool:
        all_carts = self._load()
        if _find_active_cart(all_carts, customer_id) is not None:
            return False
        new_cart = {
            "cart_id": len(all_carts) + 1,
            "customer_id": customer_id,
            "items": [],
            "checkout_status": False,
        }
        all_carts.append(new_cart)
        self._save(all_carts)
        return True

    def cart_add_item_to_cart_repo(self, customer_id: int, item: dict) -> dict | None:
        all_carts = self._load()
        cart = _find_active_cart(all_carts, customer_id)
        if cart is None:
            return None

        existing = _find_cart_item(cart, item["item_id"])
        if existing is None:
            cart["items"].append(item)
        else:
            existing["quantity"] += item["quantity"]

        self._save(all_carts)
        return cart

    def cart_edit_item_repo(self, customer_id: int, item_id: int, quantity: int) -> dict | None:
        all_carts = self._load()
        cart = _find_active_cart(all_carts, customer_id)
        if cart is None:
            return None
        item = _find_cart_item(cart, item_id)
        if item is None:
            return None

        if quantity <= 0:
            cart["items"].remove(item)
        else:
            item["quantity"] = quantity

        self._save(all_carts)
        return cart

    def cart_empty_items_repo(self, customer_id: int) -> dict | None:
        all_carts = self._load()
        cart = _find_active_cart(all_carts, customer_id)
        if cart is None:
            return None

        cart["items"] = []
        self._save(all_carts)
        return cart

    def cart_view_by_customer_repo(self, customer_id: int) -> dict | None:
        return _find_active_cart(self._load(), customer_id)

    def cart_repo_has_reference(
        self, restaurant_id: int, item_id: int | None = None
    ) -> bool:
        return any(
            line["restaurant_id"] == restaurant_id
            and (item_id is None or line["item_id"] == item_id)
            for cart in self._load()
            for line in cart["items"]
        )


def _find_active_cart(carts: list[dict], customer_id: int) -> dict | None:
    for cart in carts:
        if cart["customer_id"] == customer_id and not cart.get("checkout_status", False):
            return cart
    return None


def _find_cart_item(cart: dict, item_id: int) -> dict | None:
    for item in cart["items"]:
        if item["item_id"] == item_id:
            return item
    return None
