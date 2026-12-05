from typing import Protocol


from app.repositories.json_store import data_lock
from app.schemas.shopping_cart import ShoppingCartRead, ItemInCartCreate

from app.services.menu_item_service import menu_service_get_by_id, menu_service_get_by_keys
from app.services.account_service import require_active_customer
from app.services.restaurant_service import restaurant_service_get_by_id
from app.errors import (
    CartItemNotFoundError,
    CartNotFoundError,
    CartRestaurantMismatchError,
    MenuItemIsNotAvailableError,
    RestaurantUnavailableError,
)


class CartStore(Protocol):
    def cart_view_by_customer_repo(self, customer_id: int) -> dict | None: ...
    def cart_add_item_to_cart_repo(self, customer_id: int, item: dict) -> dict | None: ...
    def cart_edit_item_repo(self, customer_id: int, item_id: int, quantity: int) -> dict | None: ...
    def cart_empty_items_repo(self, customer_id: int) -> dict | None: ...
    def cart_repo_get_create_cart(self, customer_id: int) -> bool: ...


class shopping_cart_service:
    DELIVERY_FEE = 0

    def __init__(self, repository: CartStore):
        self.repository = repository

    def cart_add_item_to_cart_service(
        self, customer_id: int, restaurant_id: int, item_id: int, quantity: int
    ) -> ShoppingCartRead:
        with data_lock:
            repository = self.repository
            require_active_customer(customer_id)

            if not restaurant_service_get_by_id(restaurant_id).availability:
                raise RestaurantUnavailableError(f"Restaurant {restaurant_id} is not available")

            item = menu_service_get_by_id(restaurant_id, item_id)
            if not item.availability:
                raise MenuItemIsNotAvailableError(f"Menu item {item_id} is not available")

            cart = repository.cart_view_by_customer_repo(customer_id)
            if cart is not None and cart["items"]:
                if item.restaurant_id != cart["items"][0]["restaurant_id"]:
                    raise CartRestaurantMismatchError("Cart items must come from the same restaurant")

            item_to_add = ItemInCartCreate(
                item_id=item.item_id,
                restaurant_id=item.restaurant_id,
                name=item.name,
                price=item.price,
                availability=item.availability,
                quantity=quantity,
            )

            if cart is None:
                repository.cart_repo_get_create_cart(customer_id)

            updated_cart = repository.cart_add_item_to_cart_repo(
                customer_id, item_to_add.model_dump()
            )
            if updated_cart is None:
                raise CartNotFoundError(f"No active cart for customer {customer_id}")
            return self._to_read(updated_cart)

    def cart_edit_item_to_cart_service(self, customer_id: int, item_id: int, quantity: int) -> ShoppingCartRead:
        with data_lock:
            repository = self.repository
            require_active_customer(customer_id)

            cart = repository.cart_edit_item_repo(customer_id, item_id, quantity)
            if cart is None:
                raise CartItemNotFoundError(
                    f"No item {item_id} in cart for customer {customer_id}"
                )
            return self._to_read(cart)

    def cart_remove_item_from_cart_service(self, customer_id: int, item_id: int) -> ShoppingCartRead:
        return self.cart_edit_item_to_cart_service(customer_id, item_id, 0)

    def cart_empty_items_service(self, customer_id: int) -> ShoppingCartRead:
        with data_lock:
            repository = self.repository
            require_active_customer(customer_id)
            cart = repository.cart_empty_items_repo(customer_id)

            if cart is None:
                raise CartNotFoundError(f"No cart for customer {customer_id}")
            return self._to_read(cart)

    def cart_view_by_customer_service(self, customer_id: int) -> ShoppingCartRead:
        with data_lock:
            repository = self.repository
            require_active_customer(customer_id)

            cart = repository.cart_view_by_customer_repo(customer_id)
            if cart is None:
                raise CartNotFoundError(f"No cart for customer {customer_id}")
            return self._to_read(cart)

    def _to_read(self, cart: dict) -> ShoppingCartRead:
        cart_lines = cart["items"]
        menu_items = menu_service_get_by_keys({
            (line["restaurant_id"], line["item_id"]) for line in cart_lines
        })
        items = []
        for line in cart_lines:
            current = menu_items.get((line["restaurant_id"], line["item_id"]))
            if current is None:
                # Keep a missing item visible so the customer can remove it.
                items.append(line)
            else:
                items.append({**line, "price": current.price})

        subtotal = sum(line["price"] * line["quantity"] for line in items)
        total = subtotal + (self.DELIVERY_FEE if items else 0.0)
        return ShoppingCartRead(
            **{**cart, "items": items},
            subtotal=round(subtotal, 2),
            total=round(total, 2),
        )

    def total_cart_price_service(self, customer_id: int) -> float:
        return self.cart_view_by_customer_service(customer_id).total
