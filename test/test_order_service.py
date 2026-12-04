import pytest

from app.schemas.order import CheckoutCart, CheckoutCartItem
from app.schemas.menu_item import MenuItemUpdate
from app.schemas.restaurant import RestaurantUpdate
from app.services import order_service
from app.services.account_service import Forbidden
from app.services.delivery_service import (
    delivery_service_assign_driver,
    delivery_service_create,
    delivery_service_update_status,
)
from app.services.order_service import (
    ORDER_STATUSES,
    order_service_cancel,
    order_service_checkout,
    order_service_get_by_id,
    order_service_get_by_customer,
    order_service_transition,
)
from app.services.menu_item_service import menu_service_delete, menu_service_update
from app.services.restaurant_service import restaurant_service_update
from app.errors import CheckoutAddressMissingError, CheckoutCustomerInactiveError, EmptyCartError, InvalidCartError, InvalidOrderTransitionError, OrderNotFoundError, OrderPersistenceError

class FakeCartEnv:
    def __init__(self):
        self.active = True
        self.customer = ("Alice", "123 Main St")
        self.cart = CheckoutCart(
            restaurant_id=1,
            items=[
                CheckoutCartItem(item_id=1, quantity=1),
                CheckoutCartItem(item_id=2, quantity=2),
            ],
        )
        self.cleared = []
        self.cart_requested = []


@pytest.fixture
def env(monkeypatch):
    fake = FakeCartEnv()

    def get_cart(customer_id):
        fake.cart_requested.append(customer_id)
        return fake.cart

    def get_customer_details(customer_id):
        if not fake.active:
            raise Forbidden("Customer is inactive")
        return fake.customer

    monkeypatch.setattr(order_service, "_get_customer_details", get_customer_details)
    monkeypatch.setattr(order_service, "_get_active_cart", get_cart)
    monkeypatch.setattr(order_service, "_clear_cart", lambda customer_id: fake.cleared.append(customer_id))
    return fake


def test_checkout_creates_order_with_current_prices(env):
    order = order_service_checkout(7)
    assert order.order_id == 1
    assert order.customer_id == 7
    assert order.restaurant_id == 1
    assert order.status == "placed"
    assert [(i.item_id, i.name, i.unit_price, i.quantity) for i in order.items] == [
        (1, "Iced Peach Green Tea Lemonade", 0.0, 1),
        (2, "Iced Peach Black Tea Lemonade", 4.99, 2),
    ]
    assert order.total == 9.98


def test_checkout_uses_price_changed_after_adding_to_cart(env):
    menu_service_update(1, 2, MenuItemUpdate(price=6.0))
    order = order_service_checkout(7)
    assert order.total == 12.0
    assert order.items[1].unit_price == 6.0


def test_order_keeps_checkout_price_when_menu_changes_later(env):
    order = order_service_checkout(7)
    menu_service_update(1, 2, MenuItemUpdate(price=20.0))
    saved = order_service.order_repo.order_repo_get_by_id(order.order_id)
    assert saved["items"][1]["unit_price"] == 4.99
    assert saved["total"] == 9.98


def test_checkout_clears_cart_only_after_order_is_saved(env, monkeypatch):
    calls = []
    real_create = order_service.order_repo.order_repo_create

    def save(record):
        calls.append("save")
        return real_create(record)

    monkeypatch.setattr(order_service.order_repo, "order_repo_create", save)
    monkeypatch.setattr(order_service, "_clear_cart", lambda customer_id: calls.append("clear"))
    order_service_checkout(7)
    assert calls == ["save", "clear"]


def test_checkout_does_not_clear_cart_when_save_fails(env, monkeypatch):
    def save(record):
        raise OSError("disk error")

    monkeypatch.setattr(order_service.order_repo, "order_repo_create", save)
    with pytest.raises(OrderPersistenceError):
        order_service_checkout(7)
    assert env.cleared == []


def test_failed_save_leaves_no_order_and_next_order_gets_id_1(env, monkeypatch):
    store = order_service.order_repo._store
    real_save = store.save
    state = {"fail": True}

    def flaky_save(records):
        if state["fail"]:
            raise OSError("disk error")
        real_save(records)

    monkeypatch.setattr(store, "save", flaky_save)

    with pytest.raises(OrderPersistenceError):
        order_service_checkout(7)
    assert order_service_get_by_customer(7) == []
    assert env.cleared == []

    state["fail"] = False
    assert order_service_checkout(7).order_id == 1


def test_checkout_removes_order_when_clearing_cart_fails(env, monkeypatch):
    def broken_clear(customer_id):
        raise OSError("cart file error")

    monkeypatch.setattr(order_service, "_clear_cart", broken_clear)
    with pytest.raises(OrderPersistenceError):
        order_service_checkout(7)
    assert order_service_get_by_customer(7) == []
    assert len(env.cart.items) == 2


def test_checkout_reports_uncertain_outcome_when_order_removal_also_fails(env, monkeypatch):
    def broken_clear(customer_id):
        raise OSError("cart file error")

    def broken_delete(order_id):
        raise OSError("disk error")

    monkeypatch.setattr(order_service, "_clear_cart", broken_clear)
    monkeypatch.setattr(order_service.order_repo, "order_repo_delete", broken_delete)
    with pytest.raises(OrderPersistenceError, match="uncertain"):
        order_service_checkout(7)

def test_checkout_empty_cart(env):
    env.cart = CheckoutCart(restaurant_id=1, items=[])
    with pytest.raises(EmptyCartError):
        order_service_checkout(7)
    assert env.cleared == []
    assert order_service.order_repo.order_repo_get_by_id(1) is None


def test_checkout_unavailable_item(env):
    menu_service_update(1, 2, MenuItemUpdate(availability=False))
    with pytest.raises(InvalidCartError):
        order_service_checkout(7)
    assert env.cleared == []
    assert order_service.order_repo.order_repo_get_by_id(1) is None


def test_checkout_item_from_another_restaurant(env):
    env.cart = CheckoutCart(restaurant_id=1, items=[CheckoutCartItem(item_id=3, quantity=1)])
    with pytest.raises(InvalidCartError):
        order_service_checkout(7)
    assert env.cleared == []


def test_checkout_inactive_customer(env):
    env.active = False
    with pytest.raises(CheckoutCustomerInactiveError):
        order_service_checkout(7)
    assert env.cart_requested == []
    assert env.cleared == []
    assert order_service.order_repo.order_repo_get_by_id(1) is None

def test_order_service_get_by_id(env):
    created = order_service_checkout(7)
    assert order_service_get_by_id(created.order_id) == created


def test_order_service_get_by_id_keeps_checkout_price(env):
    created = order_service_checkout(7)
    menu_service_update(1, 2, MenuItemUpdate(price=20.0))
    order = order_service_get_by_id(created.order_id)
    assert order.items[1].unit_price == 4.99
    assert order.total == 9.98


def test_order_service_get_by_id_not_found():
    with pytest.raises(OrderNotFoundError):
        order_service_get_by_id(999)

def test_order_service_get_by_customer(env):
    first = order_service_checkout(7)
    second = order_service_checkout(7)
    order_service_checkout(8)
    assert order_service_get_by_customer(7) == [first, second]


def test_order_service_get_by_customer_none():
    assert order_service_get_by_customer(999) == []


def test_checkout_saves_restaurant_name_snapshot(env):
    order = order_service_checkout(7)
    assert order.restaurant_name == "Green Bowl Cafe"


def test_order_keeps_restaurant_name_when_restaurant_is_renamed_later(env):
    created = order_service_checkout(7)
    restaurant_service_update(1, RestaurantUpdate(name="Renamed Cafe"))
    assert order_service_get_by_id(created.order_id).restaurant_name == "Green Bowl Cafe"


def test_order_saved_without_restaurant_name_is_still_readable():
    record = order_service.order_repo.order_repo_create(
        {
            "customer_id": 7,
            "restaurant_id": 1,
            "items": [{"item_id": 2, "name": "Iced Peach Black Tea Lemonade", "unit_price": 4.99, "quantity": 2}],
            "total": 9.98,
            "status": "placed",
            "created_at": "2026-11-01T00:00:00+00:00",
        }
    )
    order = order_service_get_by_id(record["order_id"])
    assert order.restaurant_name is None
    assert order.customer_name is None
    assert order.delivery_address is None

def test_checkout_saves_customer_name_and_delivery_address_snapshot(env):
    order = order_service_checkout(7)
    assert order.customer_name == "Alice"
    assert order.delivery_address == "123 Main St"


def test_order_keeps_address_when_customer_details_change_later(env):
    first = order_service_checkout(7)
    env.customer = ("Alice B", "456 Other St")
    second = order_service_checkout(7)
    saved = order_service_get_by_id(first.order_id)
    assert (saved.customer_name, saved.delivery_address) == ("Alice", "123 Main St")
    assert (second.customer_name, second.delivery_address) == ("Alice B", "456 Other St")

def test_checkout_without_delivery_address(env):
    env.customer = ("Alice", None)
    with pytest.raises(CheckoutAddressMissingError):
        order_service_checkout(7)
    assert env.cart_requested == []
    assert env.cleared == []
    assert order_service.order_repo.order_repo_get_by_id(1) is None

def test_checkout_removed_item(env):
    menu_service_delete(1, 2)
    with pytest.raises(InvalidCartError):
        order_service_checkout(7)
    assert env.cleared == []
    assert order_service.order_repo.order_repo_get_by_id(1) is None


def test_checkout_unavailable_restaurant(env):
    restaurant_service_update(1, RestaurantUpdate(availability=False))
    with pytest.raises(InvalidCartError):
        order_service_checkout(7)
    assert env.cleared == []
    assert order_service.order_repo.order_repo_get_by_id(1) is None


def test_checkout_removed_restaurant(env):
    env.cart = CheckoutCart(restaurant_id=999, items=[CheckoutCartItem(item_id=2, quantity=1)])
    with pytest.raises(InvalidCartError):
        order_service_checkout(7)
    assert env.cleared == []
    assert order_service.order_repo.order_repo_get_by_id(1) is None


def test_checkout_total_is_rounded_to_two_decimals(env):
    menu_service_update(1, 2, MenuItemUpdate(price=0.1))
    env.cart = CheckoutCart(restaurant_id=1, items=[CheckoutCartItem(item_id=2, quantity=3)])
    order = order_service_checkout(7)
    assert order.total == 0.3


def test_order_keeps_item_name_when_menu_item_is_renamed_later(env):
    created = order_service_checkout(7)
    menu_service_update(1, 2, MenuItemUpdate(name="Renamed Tea"))
    order = order_service_get_by_id(created.order_id)
    assert order.items[1].name == "Iced Peach Black Tea Lemonade"


def test_order_stays_readable_when_restaurant_becomes_unavailable_later(env):
    created = order_service_checkout(7)
    restaurant_service_update(1, RestaurantUpdate(availability=False))
    order = order_service_get_by_id(created.order_id)
    assert order.restaurant_name == "Green Bowl Cafe"
    assert order.total == created.total




# Order lifecycle: the allowed changes, written out here on purpose (not read from the service),
# so a wrong entry in the service's table makes a test fail.
EXPECTED_TRANSITIONS = {
    "placed": {"confirmed", "cancelled"},
    "confirmed": {"preparing", "cancelled"},
    "preparing": {"ready"},
    "ready": {"out_for_delivery"},
    "out_for_delivery": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}


# Every (current status, new status) pair is checked.
@pytest.mark.parametrize("current", ORDER_STATUSES)
@pytest.mark.parametrize("new", ORDER_STATUSES)
def test_transition_follows_the_allowed_table(env, current, new):
    order = order_service_checkout(7)
    changes = {"status": current}
    if new in ("out_for_delivery", "delivered"):
        changes["delivery"] = {
            "delivery_id": order.order_id,
            "order_id": order.order_id,
            "status": "pending" if new == "out_for_delivery" else "out_for_delivery",
            "driver_name": "Alex",
            "delivery_address": order.delivery_address,
        }
    order_service.order_repo.order_repo_update(order.order_id, changes)

    def transition():
        if new == "out_for_delivery":
            delivery_service_update_status(order.order_id, "out_for_delivery")
        elif new == "delivered":
            delivery_service_update_status(order.order_id, "completed")
        else:
            order_service_transition(order.order_id, new)

    if new in EXPECTED_TRANSITIONS[current]:
        transition()
        assert order_service_get_by_id(order.order_id).status == new
    else:
        with pytest.raises(InvalidOrderTransitionError):
            transition()
        assert order_service_get_by_id(order.order_id).status == current


def test_transition_staff_can_move_placed_to_confirmed(env):
    order = order_service_checkout(7)
    assert order_service_transition(order.order_id, "confirmed").status == "confirmed"


@pytest.mark.parametrize("delivery_status", ["out_for_delivery", "delivered"])
def test_transition_staff_cannot_set_delivery_only_status(env, delivery_status):
    order = order_service_checkout(7)
    order_service.order_repo.order_repo_update(order.order_id, {"status": "ready"})
    with pytest.raises(InvalidOrderTransitionError):
        order_service_transition(order.order_id, delivery_status)
    assert order_service_get_by_id(order.order_id).status == "ready"


def test_transition_delivery_can_move_ready_to_out_for_delivery_then_delivered(env):
    order = order_service_checkout(7)
    order_service.order_repo.order_repo_update(order.order_id, {"status": "ready"})
    delivery_service_create(order.order_id)
    delivery_service_assign_driver(order.order_id, "Alex")
    assert delivery_service_update_status(order.order_id, "out_for_delivery").status == "out_for_delivery"
    assert order_service_get_by_id(order.order_id).status == "out_for_delivery"

    assert delivery_service_update_status(order.order_id, "completed").status == "completed"
    assert order_service_get_by_id(order.order_id).status == "delivered"


def test_transition_unknown_status_is_rejected(env):
    order = order_service_checkout(7)
    with pytest.raises(InvalidOrderTransitionError):
        order_service_transition(order.order_id, "teleported")
    assert order_service_get_by_id(order.order_id).status == "placed"


def test_transition_order_not_found(env):
    with pytest.raises(OrderNotFoundError):
        order_service_transition(999, "confirmed")



# Cancel: only placed and confirmed orders can be cancelled by their customer.
@pytest.mark.parametrize("status", ORDER_STATUSES)
def test_cancel_works_only_for_placed_and_confirmed(env, status):
    order = order_service_checkout(7)
    order_service.order_repo.order_repo_update(order.order_id, {"status": status})

    if status in ("placed", "confirmed"):
        assert order_service_cancel(order.order_id, 7).status == "cancelled"
        assert order_service_get_by_id(order.order_id).status == "cancelled"
    else:
        with pytest.raises(InvalidOrderTransitionError):
            order_service_cancel(order.order_id, 7)
        assert order_service_get_by_id(order.order_id).status == status


def test_cancel_another_customers_order_is_forbidden(env):
    order = order_service_checkout(7)
    with pytest.raises(Forbidden):
        order_service_cancel(order.order_id, 8)
    assert order_service_get_by_id(order.order_id).status == "placed"


def test_cancel_order_not_found(env):
    with pytest.raises(OrderNotFoundError):
        order_service_cancel(999, 7)


def test_cancelled_order_keeps_its_snapshot_and_stays_in_history(env):
    before = order_service_checkout(7)
    order_service_cancel(before.order_id, 7)

    after = order_service_get_by_id(before.order_id)
    assert after.status == "cancelled"
    assert after.model_dump(exclude={"status"}) == before.model_dump(exclude={"status"})
    assert [o.order_id for o in order_service_get_by_customer(7)] == [before.order_id]


def test_cancelled_order_cannot_change_again(env):
    order = order_service_checkout(7)
    order_service_cancel(order.order_id, 7)
    with pytest.raises(InvalidOrderTransitionError):
        order_service_transition(order.order_id, "confirmed")
    with pytest.raises(InvalidOrderTransitionError):
        order_service_cancel(order.order_id, 7)