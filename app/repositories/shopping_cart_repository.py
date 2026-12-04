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
        """
        get customer cart, if they do not have one create one for them with empty cart

        return ```bool``` False or True

        """
        all_carts = self._load()
        
        for cart in all_carts:
            if cart["customer_id"] == customer_id and not cart.get("checkout_status", False):
                return False
        new_cart = {"cart_id": len(all_carts) + 1, "customer_id": customer_id, "items": [], "checkout_status": False}
        all_carts.append(new_cart)
        self._save(all_carts)
        return True

    def cart_add_item_to_cart_repo(self, customer_id: int, item: dict) -> dict | None:
        """
        add new item to associate customer cart

        return new dict of cart or None

        """
        all_carts = self._load()
        for cart in all_carts:
            if cart["customer_id"] == customer_id and not cart.get("checkout_status", False):
                existing = None
                for line in cart["items"]:
                    if line["item_id"] == item["item_id"]:
                        existing = line
                        break

                if existing is None:
                    cart["items"].append(item)
                else:
                    existing["quantity"] += item["quantity"]

                self._save(all_carts)
                return cart
        return None

    def cart_edit_item_repo(self, customer_id: int, item_id: int, quantity: int) ->dict | None:
        """ 
        This function can be able to edit items in side cart that is associated with the customer id
        and return new dict of cart
        """
        all_carts = self._load()
        for cart in all_carts:
            if cart["customer_id"] == customer_id and not cart.get("checkout_status", False):
                for cart_item in cart["items"]:
                    if cart_item["item_id"] == item_id:
                        if quantity <= 0:
                            cart["items"].remove(cart_item)
                        else:
                            cart_item["quantity"] = quantity
                        self._save(all_carts)
                        return cart
        return None

    def cart_empty_items_repo(self, customer_id: int) -> dict| None:
        all_carts = self._load()
        for cart in all_carts:
            if cart["customer_id"] == customer_id and not cart.get("checkout_status", False):
                cart["items"] = []
                self._save(all_carts)
                return cart
        return None

    def cart_view_by_customer_repo(self, customer_id: int) -> dict | None:
        all_carts = self._load()
        for cart in all_carts:
            if cart["customer_id"] == customer_id and not cart.get("checkout_status", False):
                return cart
        return None

    def cart_repo_has_reference(
        self, restaurant_id: int, item_id: int | None = None
    ) -> bool:
        return any(
            line["restaurant_id"] == restaurant_id
            and (item_id is None or line["item_id"] == item_id)
            for cart in self._load()
            for line in cart["items"]
        )