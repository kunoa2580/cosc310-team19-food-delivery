import pytest

from app.schemas.order import CheckoutCart, CheckoutCartItem
from app.schemas.account import Registration
from app.services.account_service import create_account
from app.services import order_service


class FakeCartEnv:
    def __init__(self):
        self.active = True
        self.customer = ("Alice", "123 Main St")
        self.cart = CheckoutCart(
            restaurant_id=1,
            items=[CheckoutCartItem(item_id=2, quantity=2)],
        )
        self.cleared = []


@pytest.fixture
def signed_in(client):
    response = client.post(
        "/customers",
        json={"name": "Alice", "email": "alice@example.com", "password": "correct-password"},
    )
    customer_id = response.json()["id"]
    token = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "correct-password"},
    ).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    return customer_id


@pytest.fixture
def env(monkeypatch):
    fake = FakeCartEnv()
    monkeypatch.setattr(order_service, "_customer_is_active", lambda customer_id: fake.active)
    monkeypatch.setattr(order_service, "_get_customer_details", lambda customer_id: fake.customer)
    monkeypatch.setattr(order_service, "_get_active_cart", lambda customer_id: fake.cart)
    monkeypatch.setattr(order_service, "_clear_cart", lambda customer_id: fake.cleared.append(customer_id))
    return fake


def test_order_route_checkout_good(client, env, signed_in):
    response = client.post(f"/customers/{signed_in}/checkout")
    data = response.json()
    assert response.status_code == 201
    assert data["order_id"] == 1
    assert data["customer_id"] == signed_in
    assert data["restaurant_id"] == 1
    assert data["status"] == "placed"
    assert data["total"] == 9.98
    assert data["items"] == [
        {"item_id": 2, "name": "Iced Peach Black Tea Lemonade", "unit_price": 4.99, "quantity": 2}
    ]
    assert env.cleared == [signed_in]


def test_order_route_checkout_empty_cart(client, env, signed_in):
    env.cart = CheckoutCart(restaurant_id=1, items=[])
    response = client.post(f"/customers/{signed_in}/checkout")
    assert response.status_code == 400
    assert response.json()["detail"] == "Cannot check out an empty cart"
    assert env.cleared == []

def test_order_route_checkout_without_delivery_address(client, env, signed_in):
    env.customer = ("Alice", None)
    response = client.post(f"/customers/{signed_in}/checkout")
    assert response.status_code == 400
    assert response.json()["detail"] == "Add a delivery address before checking out"
    assert env.cleared == []

def test_order_route_checkout_inactive_customer(client, env, signed_in):
    env.active = False
    response = client.post(f"/customers/{signed_in}/checkout")
    assert response.status_code == 403
    assert response.json()["detail"] == f"Customer {signed_in} is not active"
    assert env.cleared == []


def test_order_route_checkout_without_sign_in(client, env):
    response = client.post("/customers/1/checkout")
    assert response.status_code == 401
    assert env.cleared == []


def test_order_route_checkout_for_another_customer(client, env, signed_in):
    response = client.post(f"/customers/{signed_in + 1}/checkout")
    assert response.status_code == 403
    assert env.cleared == []


def test_order_route_get_by_id_good(client, env, signed_in):
    created = client.post(f"/customers/{signed_in}/checkout").json()
    response = client.get(f"/orders/{created['order_id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_order_route_get_by_id_not_found(client, signed_in):
    response = client.get("/orders/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Order 999 was not found"


def test_order_route_get_by_id_without_sign_in(client, env, signed_in):
    created = client.post(f"/customers/{signed_in}/checkout").json()
    client.headers.pop("Authorization")
    response = client.get(f"/orders/{created['order_id']}")
    assert response.status_code == 401


def test_order_route_get_by_id_of_another_customer(client, env, signed_in):
    created = client.post(f"/customers/{signed_in}/checkout").json()
    client.post(
        "/customers",
        json={"name": "Bob", "email": "bob@example.com", "password": "correct-password"},
    )
    token = client.post(
        "/auth/login",
        json={"email": "bob@example.com", "password": "correct-password"},
    ).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    response = client.get(f"/orders/{created['order_id']}")
    assert response.status_code == 403


def test_order_route_get_by_customer_good(client, env, signed_in):
    first = client.post(f"/customers/{signed_in}/checkout").json()
    second = client.post(f"/customers/{signed_in}/checkout").json()
    response = client.get(f"/customers/{signed_in}/orders")
    assert response.status_code == 200
    assert response.json() == [first, second]


def test_order_route_get_by_customer_none(client, signed_in):
    response = client.get(f"/customers/{signed_in}/orders")
    assert response.status_code == 200
    assert response.json() == []

def test_order_route_checkout_cart_clear_failure_returns_500_and_removes_order(client, env, signed_in, monkeypatch):
    def broken_clear(customer_id):
        raise OSError("cart file error")

    monkeypatch.setattr(order_service, "_clear_cart", broken_clear)
    response = client.post(f"/customers/{signed_in}/checkout")
    assert response.status_code == 500
    assert response.json()["detail"] == "Could not clear the cart, so the order was not placed. Your cart was not changed, please try again."
    history = client.get(f"/customers/{signed_in}/orders")
    assert history.status_code == 200
    assert history.json() == []

def test_order_route_get_by_customer_without_sign_in(client, signed_in):
    client.headers.pop("Authorization")
    response = client.get(f"/customers/{signed_in}/orders")
    assert response.status_code == 401


def test_order_route_get_by_customer_unknown_customer(client, signed_in):
    response = client.get("/customers/999/orders")
    assert response.status_code == 404


def test_order_route_get_by_customer_of_another_customer(client, env, signed_in):
    client.post(f"/customers/{signed_in}/checkout")
    other = client.post(
        "/customers",
        json={"name": "Bob", "email": "bob@example.com", "password": "correct-password"},
    ).json()["id"]
    response = client.get(f"/customers/{other}/orders")
    assert response.status_code == 403

def test_order_route_checkout_save_failure_returns_500_and_keeps_cart(client, env, signed_in, monkeypatch):
    def broken_save(records):
        raise OSError("disk error")

    monkeypatch.setattr(order_service.order_repo._store, "save", broken_save)
    response = client.post(f"/customers/{signed_in}/checkout")
    assert response.status_code == 500
    assert response.json()["detail"] == "Could not save the order. Your cart was not changed, please try again."
    assert env.cleared == []
    history = client.get(f"/customers/{signed_in}/orders")
    assert history.status_code == 200
    assert history.json() == []



def staff_headers(client, email, role, restaurant_ids):
    create_account(
        Registration(name=email, email=email, password="correct-password"),
        role=role,
        restaurant_ids=restaurant_ids,
    )
    token = client.post(
        "/auth/login", json={"email": email, "password": "correct-password"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_order_route_status_restaurant_can_confirm_its_order(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    headers = staff_headers(client, "shop@example.com", "restaurant", [1])
    response = client.patch(f"/orders/{order['order_id']}/status", json={"status": "confirmed"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"
    assert client.get(f"/orders/{order['order_id']}").json()["status"] == "confirmed"


def test_order_route_status_admin_can_confirm_any_order(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    headers = staff_headers(client, "boss@example.com", "admin", [])
    response = client.patch(f"/orders/{order['order_id']}/status", json={"status": "confirmed"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"


def test_order_route_status_change_not_allowed_returns_409(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    headers = staff_headers(client, "shop@example.com", "restaurant", [1])
    response = client.patch(f"/orders/{order['order_id']}/status", json={"status": "ready"}, headers=headers)
    assert response.status_code == 409
    assert client.get(f"/orders/{order['order_id']}").json()["status"] == "placed"


def test_order_route_status_delivery_only_status_returns_409(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    order_service.order_repo.order_repo_update(order["order_id"], {"status": "ready"})
    headers = staff_headers(client, "shop@example.com", "restaurant", [1])
    response = client.patch(f"/orders/{order['order_id']}/status", json={"status": "out_for_delivery"}, headers=headers)
    assert response.status_code == 409
    assert client.get(f"/orders/{order['order_id']}").json()["status"] == "ready"


def test_order_route_status_customer_gets_403(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    response = client.patch(f"/orders/{order['order_id']}/status", json={"status": "confirmed"})
    assert response.status_code == 403
    assert client.get(f"/orders/{order['order_id']}").json()["status"] == "placed"


def test_order_route_status_other_restaurant_gets_403(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    headers = staff_headers(client, "other@example.com", "restaurant", [2])
    response = client.patch(f"/orders/{order['order_id']}/status", json={"status": "confirmed"}, headers=headers)
    assert response.status_code == 403
    assert client.get(f"/orders/{order['order_id']}").json()["status"] == "placed"


def test_order_route_status_without_sign_in_gets_401(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    client.headers.pop("Authorization")
    response = client.patch(f"/orders/{order['order_id']}/status", json={"status": "confirmed"})
    assert response.status_code == 401


def test_order_route_status_unknown_order_gets_404(client, signed_in):
    headers = staff_headers(client, "boss@example.com", "admin", [])
    response = client.patch("/orders/999/status", json={"status": "confirmed"}, headers=headers)
    assert response.status_code == 404


def test_order_route_status_unknown_status_value_gets_422(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    headers = staff_headers(client, "boss@example.com", "admin", [])
    response = client.patch(f"/orders/{order['order_id']}/status", json={"status": "teleported"}, headers=headers)
    assert response.status_code == 422



def test_order_route_get_by_id_restaurant_can_view_its_order(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    headers = staff_headers(client, "shop@example.com", "restaurant", [1])
    response = client.get(f"/orders/{order['order_id']}", headers=headers)
    assert response.status_code == 200
    assert response.json() == order


def test_order_route_get_by_id_other_restaurant_gets_403(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    headers = staff_headers(client, "other@example.com", "restaurant", [2])
    response = client.get(f"/orders/{order['order_id']}", headers=headers)
    assert response.status_code == 403


def test_order_route_get_by_id_admin_can_view_any_order(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    headers = staff_headers(client, "boss@example.com", "admin", [])
    response = client.get(f"/orders/{order['order_id']}", headers=headers)
    assert response.status_code == 200
    assert response.json() == order




def test_order_route_cancel_placed_order(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    response = client.post(f"/orders/{order['order_id']}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


@pytest.mark.parametrize("status", ["preparing", "ready", "out_for_delivery", "delivered", "cancelled"])
def test_order_route_cancel_ineligible_order_returns_409(client, env, signed_in, status):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    order_service.order_repo.order_repo_update(order["order_id"], {"status": status})
    response = client.post(f"/orders/{order['order_id']}/cancel")
    assert response.status_code == 409
    assert client.get(f"/orders/{order['order_id']}").json()["status"] == status


def test_order_route_cancel_another_customers_order_returns_403(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    client.post(
        "/customers",
        json={"name": "Bob", "email": "bob@example.com", "password": "correct-password"},
    )
    token = client.post(
        "/auth/login",
        json={"email": "bob@example.com", "password": "correct-password"},
    ).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token}"
    response = client.post(f"/orders/{order['order_id']}/cancel")
    assert response.status_code == 403
    admin = staff_headers(client, "boss@example.com", "admin", [])
    assert client.get(f"/orders/{order['order_id']}", headers=admin).json()["status"] == "placed"


def test_order_route_cancel_without_sign_in_returns_401(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    client.headers.pop("Authorization")
    response = client.post(f"/orders/{order['order_id']}/cancel")
    assert response.status_code == 401


def test_order_route_cancel_unknown_order_returns_404(client, signed_in):
    response = client.post("/orders/999/cancel")
    assert response.status_code == 404


def test_order_route_cancelled_order_is_still_returned_with_its_snapshot(client, env, signed_in):
    order = client.post(f"/customers/{signed_in}/checkout").json()
    client.post(f"/orders/{order['order_id']}/cancel")
    cancelled = {**order, "status": "cancelled"}
    assert client.get(f"/orders/{order['order_id']}").json() == cancelled
    assert client.get(f"/customers/{signed_in}/orders").json() == [cancelled]